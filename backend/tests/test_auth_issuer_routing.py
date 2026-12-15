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


def test_legacy_token_routes_directly_to_legacy_verification(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")

    def unavailable(*args, **kwargs):
        raise FirebaseAuthConfigurationError("Firebase unavailable")

    monkeypatch.setattr(identity, "verify_firebase_id_token", unavailable)

    def handler(request):
        assert request.url.path == "/auth/v1/user"
        return httpx.Response(200, json={"id": "verified-legacy-user"})

    assert resolve(token("https://db.example/auth/v1"), handler) == "verified-legacy-user"


def test_forged_legacy_hint_cannot_authenticate(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    with pytest.raises(HTTPException) as exc:
        resolve(token("https://db.example/auth/v1"), lambda request: httpx.Response(401))
    assert exc.value.status_code == 401


def test_disabled_firebase_does_not_route_to_legacy(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "false")
    with pytest.raises(HTTPException) as exc:
        resolve(token("https://securetoken.google.com/demo"), lambda request: pytest.fail("Unexpected fallback"))
    assert exc.value.status_code == 401


@pytest.mark.parametrize("value", ["", "a.b.c", "a.____.c", "x" * 16385])
def test_malformed_issuer_hint(value):
    assert identity.token_issuer_hint(value) is None
