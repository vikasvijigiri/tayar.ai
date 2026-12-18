import asyncio
from unittest.mock import AsyncMock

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


@pytest.mark.parametrize("payload", [None, {}, {"id": "wrong-owner"}])
def test_mapping_integrity(monkeypatch, payload):
    monkeypatch.setattr(identity, "verify_firebase_id_token", lambda token, check_revoked: {"uid": "verified"})
    monkeypatch.setattr(identity, "ensure_user", AsyncMock(return_value=payload))
    with pytest.raises(HTTPException) as exc:
        resolve(lambda request: pytest.fail("Unexpected legacy fallback"))
    assert (exc.value.status_code, exc.value.detail) == (502, "Firebase learner identity is invalid.")


def test_verified_subject_and_revocation_required(monkeypatch):
    def verify(token, check_revoked):
        assert token == "test-token"
        assert check_revoked is True
        return {"uid": "verified"}

    monkeypatch.setattr(identity, "verify_firebase_id_token", verify)
    ensure = AsyncMock(return_value={"id": "verified"})
    monkeypatch.setattr(identity, "ensure_user", ensure)
    assert resolve(lambda request: pytest.fail("Unexpected legacy fallback")) == "verified"
    ensure.assert_awaited_once_with("verified")


@pytest.mark.parametrize("reason", ["expired", "revoked", "invalid"])
def test_rejected_credentials_do_not_read_identity_mapping(monkeypatch, reason):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    def verify(*args, **kwargs):
        raise FirebaseTokenError(reason)
    monkeypatch.setattr(identity, "verify_firebase_id_token", verify)
    def handler(request):
        pytest.fail("Unexpected legacy fallback")
    with pytest.raises(HTTPException) as exc:
        resolve(handler)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid or expired access token."
