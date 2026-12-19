import asyncio
import base64
import json

import httpx
import pytest
from fastapi import HTTPException

from app import identity
from app.firebase_auth import FirebaseAuthConfigurationError, FirebaseTokenError


def token(issuer):
    payload = base64.urlsafe_b64encode(json.dumps({"iss": issuer, "sub": "untrusted"}).encode())
    return "header." + payload.decode().rstrip("=") + ".signature"


def resolve(value, handler):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await identity.resolve_app_user_id(client, value, "https://db.example", "anon", "service")
    return asyncio.run(run())


@pytest.mark.parametrize("reason", ["invalid", "revoked", "expired"])
def test_firebase_rejection_never_falls_back(monkeypatch, reason):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")

    def reject(*args, **kwargs):
        raise FirebaseTokenError(reason)

    monkeypatch.setattr(identity, "verify_firebase_id_token", reject)
    with pytest.raises(HTTPException) as exc:
        resolve(token("https://securetoken.google.com/demo"), lambda request: pytest.fail("Unexpected fallback"))
    assert exc.value.status_code == 401


def test_legacy_issuer_does_not_bypass_unavailable_firebase(monkeypatch):
    def unavailable(*args, **kwargs):
        raise FirebaseAuthConfigurationError("Firebase unavailable")

    monkeypatch.setattr(identity, "verify_firebase_id_token", unavailable)
    with pytest.raises(HTTPException) as exc:
        resolve(token("https://db.example/auth/v1"), lambda request: pytest.fail("Unexpected fallback"))
    assert exc.value.status_code == 503


@pytest.mark.parametrize("issuer", ["https://db.example/auth/v1", "https://securetoken.google.com/demo"])
def test_unverified_issuer_cannot_authenticate(monkeypatch, issuer):
    def reject(*args, **kwargs):
        raise FirebaseTokenError("invalid")

    monkeypatch.setattr(identity, "verify_firebase_id_token", reject)
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "false")
    with pytest.raises(HTTPException) as exc:
        resolve(token(issuer), lambda request: pytest.fail("Unexpected fallback"))
    assert exc.value.status_code == 401


@pytest.mark.parametrize("value", ["", "a.b.c", "a.____.c", "x" * 16385])
def test_malformed_issuer_hint(value):
    assert identity.token_issuer_hint(value) is None
