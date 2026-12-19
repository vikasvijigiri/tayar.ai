"""Validate lifecycle identity mapping, provider receipts and safe failure modes."""
import json
import time
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import account_lifecycle, firebase_auth, main

OWNER = "11111111-1111-4111-8111-111111111111"
REQUEST = "22222222-2222-4222-8222-222222222222"
OTHER = "33333333-3333-4333-8333-333333333333"
ACTIONS = [("deletion", "DELETE MY ACCOUNT", "pending"), ("recovery", "REQUEST ACCOUNT RECOVERY", "review")]


@pytest.fixture
def legacy_lifecycle(monkeypatch):
    for key, value in {
        "ACCOUNT_DELETION_REQUESTS_ENABLED": "true",
        "ACCOUNT_RECOVERY_REQUESTS_ENABLED": "true",
        "ACCOUNT_ACCESS_ENFORCED": "true",
        "FIREBASE_AUTH_ENABLED": "true",
        "SUPABASE_URL": "https://db.example/",
        "SUPABASE_SERVICE_ROLE_KEY": "fixture-service",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(account_lifecycle, "firestore_enabled", lambda: False)
    requests = []
    replies = []

    def verify(token, *, check_revoked):
        assert token == "fixture-token"
        assert check_revoked is True
        return {"uid": "verified-firebase-subject", "auth_time": int(time.time())}

    def dispatch(request):
        requests.append(request)
        assert request.headers["apikey"] == "fixture-service"
        assert request.headers["authorization"] == "Bearer fixture-service"
        assert replies, f"Unexpected upstream request: {request.url}"
        return replies.pop(0)

    @asynccontextmanager
    async def pooled_client(timeout):
        assert timeout == 12.0
        async with httpx.AsyncClient(transport=httpx.MockTransport(dispatch)) as client:
            yield client

    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", verify)
    monkeypatch.setattr(main, "pooled_http_client", pooled_client)
    app = FastAPI()
    app.include_router(account_lifecycle.router)
    with TestClient(app) as client:
        client.headers.update({"Authorization": "Bearer fixture-token", "Idempotency-Key": REQUEST})
        yield client, requests, replies
    assert not replies


def _mapping():
    return httpx.Response(200, json=[{"app_user_id": OWNER}])


@pytest.mark.parametrize(("action", "confirmation", "status"), ACTIONS)
def test_legacy_lifecycle_maps_verified_subject_and_returns_bound_receipt(legacy_lifecycle, action, confirmation, status):
    client, requests, replies = legacy_lifecycle
    replies.extend([_mapping(), httpx.Response(200, json={"request_id": REQUEST, "status": status})])
    response = client.post(f"/v1/me/{action}-requests", json={"confirmation": confirmation})
    assert response.status_code == 202
    assert response.json() == {"request_id": REQUEST, "status": status}
    assert response.headers["Cache-Control"] == "no-store"
    assert requests[0].url.path == "/rest/v1/user_identities"
    assert requests[0].url.params["provider_subject"] == "eq.verified-firebase-subject"
    assert requests[1].url.path == f"/rest/v1/rpc/request_account_{action}"
    assert json.loads(requests[1].content) == {"p_user": OWNER, "p_request": REQUEST}


@pytest.mark.parametrize(("action", "confirmation", "status"), ACTIONS)
@pytest.mark.parametrize("case", ["wrong_id", "bad_uuid", "wrong_status", "extra", "invalid_json"])
def test_legacy_receipt_must_match_this_request(legacy_lifecycle, action, confirmation, status, case):
    client, _, replies = legacy_lifecycle
    body = {"request_id": REQUEST, "status": status}
    if case == "wrong_id":
        body["request_id"] = OTHER
    elif case == "bad_uuid":
        body["request_id"] = "not-a-uuid"
    elif case == "wrong_status":
        body["status"] = "complete"
    elif case == "extra":
        body["secret"] = "private"
    reply = httpx.Response(200, text="private malformed JSON") if case == "invalid_json" else httpx.Response(200, json=body)
    replies.extend([_mapping(), reply])
    response = client.post(f"/v1/me/{action}-requests", json={"confirmation": confirmation})
    assert response.status_code == 502
    assert "private" not in response.text
    assert OTHER not in response.text


@pytest.mark.parametrize(("code", "expected"), [("23505", 409), ("PT403", 403), ("unexpected", 503), (None, 503)])
def test_legacy_lifecycle_rejects_provider_errors_without_leaking_details(legacy_lifecycle, code, expected):
    client, _, replies = legacy_lifecycle
    error = (httpx.Response(400, text="private") if code is None else
             httpx.Response(400, json={"code": code, "message": "private"}))
    replies.extend([_mapping(), error])
    response = client.post("/v1/me/deletion-requests", json={"confirmation": "DELETE MY ACCOUNT"})
    assert response.status_code == expected
    assert "private" not in response.text


def test_legacy_lifecycle_configuration_fails_before_network(legacy_lifecycle, monkeypatch):
    client, requests, _ = legacy_lifecycle
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY")
    response = client.post("/v1/me/deletion-requests", json={"confirmation": "DELETE MY ACCOUNT"})
    assert response.status_code == 503
    assert requests == []


def test_unavailable_firebase_verifier_fails_closed(legacy_lifecycle, monkeypatch):
    client, requests, _ = legacy_lifecycle

    def unavailable(*args, **kwargs):
        raise firebase_auth.FirebaseAuthConfigurationError("private setup")

    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", unavailable)
    response = client.post("/v1/me/recovery-requests", json={"confirmation": "REQUEST ACCOUNT RECOVERY"})
    assert response.status_code == 503
    assert "private" not in response.text
    assert requests == []


@pytest.mark.parametrize(("auth_time", "expected"), [
    (1030, True), (1031, False), (700, True), (699, False),
    (True, False), (1000.0, False), ("1000", False), (None, False),
])
def test_recent_sign_in_boundary_is_strict(auth_time, expected):
    assert account_lifecycle.recent_authentication({"auth_time": auth_time}, 1000) is expected
