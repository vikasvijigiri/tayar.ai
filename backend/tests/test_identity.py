import asyncio
from unittest.mock import AsyncMock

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


def test_legacy_helper_resolves_supabase_subject(monkeypatch):
    client = FakeClient([FakeResponse(payload={"id": "11111111-1111-4111-8111-111111111111"})])
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "false")

    result = asyncio.run(
        identity.verify_legacy_supabase_user(
            client, "legacy-token", "https://db.example", "anon"
        )
    )

    assert result == "11111111-1111-4111-8111-111111111111"
    assert client.calls[0][0].endswith("/auth/v1/user")


def test_firebase_session_resolves_from_verified_uid(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(
        identity,
        "verify_firebase_id_token",
        lambda token, check_revoked: {"uid": "verified-uid"},
    )
    ensure = AsyncMock(return_value={"id": "verified-uid"})
    monkeypatch.setattr(identity, "ensure_user", ensure)
    client = FakeClient([])

    result = asyncio.run(
        identity.resolve_app_user_id(
            client, "firebase-token", "https://db.example", "anon", "service"
        )
    )

    assert result == "verified-uid"
    ensure.assert_awaited_once_with("verified-uid")
    assert not client.calls


def test_restricted_firebase_identity_is_rejected(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(
        identity,
        "verify_firebase_id_token",
        lambda token, check_revoked: {"uid": "verified-uid"},
    )

    monkeypatch.setattr(identity, "ensure_user", AsyncMock(side_effect=PermissionError("restricted")))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            identity.resolve_app_user_id(
                FakeClient([]),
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
                FakeClient([FakeResponse(payload={"id": ""})]),
                "legacy-token",
                "https://db.example",
                "anon",
            )
        )

    assert exc.value.status_code == 401
