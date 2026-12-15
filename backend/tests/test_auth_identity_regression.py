import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app import identity
from app.firebase_auth import FirebaseTokenError

USER = "11111111-1111-4111-8111-111111111111"


def resolve(handler):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await identity.resolve_app_user_id(
                client, "test-token", "https://db.example", "anon", "service"
            )
    return asyncio.run(run())


@pytest.mark.parametrize("payload, status, detail", [
    ([], 403, "Firebase account is not linked to a learner profile."),
    ([{"app_user_id": "invalid"}], 502, "Firebase identity mapping is invalid."),
    ([{"app_user_id": USER}, {"app_user_id": "22222222-2222-4222-8222-222222222222"}],
     502, "Firebase identity mapping is invalid."),
])
def test_mapping_integrity(monkeypatch, payload, status, detail):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(identity, "verify_firebase_id_token",
                        lambda token, check_revoked: {"uid": "verified"})
    with pytest.raises(HTTPException) as exc:
        resolve(lambda request: httpx.Response(200, json=payload))
    assert (exc.value.status_code, exc.value.detail) == (status, detail)


def test_verified_subject_and_revocation_required(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    def verify(token, check_revoked):
        assert token == "test-token"
        assert check_revoked is True
        return {"uid": "verified"}
    monkeypatch.setattr(identity, "verify_firebase_id_token", verify)
    def handler(request):
        assert request.url.path == "/rest/v1/user_identities"
        assert request.url.params["provider_subject"] == "eq.verified"
        assert request.url.params["provider"] == "eq.firebase"
        return httpx.Response(200, json=[{"app_user_id": USER}])
    assert resolve(handler) == USER


@pytest.mark.parametrize("reason", ["expired", "revoked", "invalid"])
def test_rejected_credentials_do_not_read_identity_mapping(monkeypatch, reason):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    def verify(*args, **kwargs):
        raise FirebaseTokenError(reason)
    monkeypatch.setattr(identity, "verify_firebase_id_token", verify)
    def handler(request):
        assert request.url.path == "/auth/v1/user"
        return httpx.Response(401, json={"message": "provider private detail"})
    with pytest.raises(HTTPException) as exc:
        resolve(handler)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid or expired access token."
