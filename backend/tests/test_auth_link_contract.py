from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi.testclient import TestClient

from app import firebase_auth, main

USER = "11111111-1111-4111-8111-111111111111"
LEGACY_SUBJECT = "33333333-3333-4333-8333-333333333333"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer test"},
                                     {"x-legacy-supabase-token": "test"}])
def test_link_requires_both_proofs(headers):
    with TestClient(main.app) as client:
        response = client.post("/v1/auth/link", headers=headers)
    assert response.status_code == 401
    assert response.json() == {"detail": "Firebase bearer token and legacy Supabase session are both required."}


@pytest.mark.parametrize("upstream, expected_status, expected_body", [
    (USER, 200, {"linked": True, "learner_id": USER}),
    ("not-a-uuid", 502, {"detail": "Account linking could not confirm the learner profile."}),
    ("22222222-2222-4222-8222-222222222222", 502,
     {"detail": "Account linking could not confirm the learner profile."}),
])
def test_link_response_matches_verified_legacy_identity(monkeypatch, upstream, expected_status, expected_body):
    for key, value in {"SUPABASE_URL": "https://db.example", "SUPABASE_ANON_KEY": "anon",
                       "SUPABASE_SERVICE_ROLE_KEY": "service"}.items():
        monkeypatch.setenv(key, value)
    def verify(token, check_revoked):
        assert token == "firebase-test"
        assert check_revoked is True
        return {"uid": "firebase-uid"}
    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", verify)
    def handler(request):
        if request.url.path == "/auth/v1/user":
            assert request.headers["authorization"] == "Bearer legacy-test"
            return httpx.Response(200, json={"id": LEGACY_SUBJECT})
        if request.url.path == "/rest/v1/user_identities":
            assert request.url.params["provider"] == "eq.supabase"
            assert request.url.params["provider_subject"] == f"eq.{LEGACY_SUBJECT}"
            return httpx.Response(200, json=[{"app_user_id": USER}])
        assert request.url.path == "/rest/v1/rpc/link_firebase_identity"
        import json
        assert json.loads(request.content) == {"p_supabase_subject": LEGACY_SUBJECT, "p_firebase_subject": "firebase-uid"}
        return httpx.Response(200, json=upstream)
    @asynccontextmanager
    async def pool(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            yield client
    monkeypatch.setattr(main, "pooled_http_client", pool)
    with TestClient(main.app) as client:
        response = client.post("/v1/auth/link", headers={
            "Authorization": "Bearer firebase-test", "x-legacy-supabase-token": "legacy-test"})
    assert response.status_code == expected_status
    assert response.json() == expected_body
