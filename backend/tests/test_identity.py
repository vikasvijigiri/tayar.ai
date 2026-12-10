import asyncio

import pytest
from fastapi import HTTPException

from app import identity


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self.payload = payload if payload is not None else []

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("upstream failure")


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


def test_legacy_session_resolves_to_supabase_subject(monkeypatch):
    client = FakeClient([FakeResponse(payload={"id": "11111111-1111-4111-8111-111111111111"})])
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "false")

    result = asyncio.run(
        identity.resolve_app_user_id(
            client, "legacy-token", "https://db.example", "anon", "service"
        )
    )

    assert result == "11111111-1111-4111-8111-111111111111"
    assert client.calls[0][0].endswith("/auth/v1/user")


def test_firebase_session_resolves_from_verified_mapping(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(
        identity,
        "verify_firebase_id_token",
        lambda token, check_revoked: {"uid": "verified-uid"},
    )
    client = FakeClient(
        [FakeResponse(payload=[{"app_user_id": "22222222-2222-4222-8222-222222222222"}])]
    )

    result = asyncio.run(
        identity.resolve_app_user_id(
            client, "firebase-token", "https://db.example", "anon", "service"
        )
    )

    assert result == "22222222-2222-4222-8222-222222222222"
    assert client.calls[0][1]["params"]["provider_subject"] == "eq.verified-uid"


def test_unlinked_firebase_identity_is_rejected(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(
        identity,
        "verify_firebase_id_token",
        lambda token, check_revoked: {"uid": "verified-uid"},
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            identity.resolve_app_user_id(
                FakeClient([FakeResponse(payload=[])]),
                "token",
                "https://db.example",
                "anon",
                "service",
            )
        )

    assert exc.value.status_code == 403


def test_firebase_configuration_error_fails_closed(monkeypatch):
    from app.firebase_auth import FirebaseAuthConfigurationError

    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")

    def fail(*args, **kwargs):
        raise FirebaseAuthConfigurationError("missing config")

    monkeypatch.setattr(identity, "verify_firebase_id_token", fail)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            identity.resolve_app_user_id(
                FakeClient([]), "token", "https://db.example", "anon", "service"
            )
        )

    assert exc.value.status_code == 503


def test_legacy_subject_must_be_nonempty():
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            identity.verify_legacy_supabase_user(
                FakeClient([FakeResponse(payload={"id": "not-a-uuid"})]),
                "legacy-token",
                "https://db.example",
                "anon",
            )
        )

    assert exc.value.status_code == 401
