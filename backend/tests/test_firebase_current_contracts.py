from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app import identity
from app.firebase_auth import FirebaseAuthConfigurationError, FirebaseTokenError


@pytest.mark.parametrize("uid", ["learner-a", "learner-b"])
def test_verified_subject_is_only_owner(monkeypatch, uid):
    import asyncio

    verify = Mock(return_value={"uid": uid})
    ensure = AsyncMock(return_value={"id": uid})
    monkeypatch.setattr(identity, "verify_firebase_id_token", verify)
    monkeypatch.setattr(identity, "ensure_user", ensure)
    assert asyncio.run(identity.resolve_app_user_id(None, "opaque-token", "", "", "")) == uid
    verify.assert_called_once_with("opaque-token", check_revoked=True)
    ensure.assert_awaited_once_with(uid)


@pytest.mark.parametrize("error,status", [(FirebaseTokenError("invalid"), 401), (FirebaseAuthConfigurationError("missing"), 503)])
def test_invalid_provider_never_reads_learner(monkeypatch, error, status):
    import asyncio

    ensure = AsyncMock()
    monkeypatch.setattr(identity, "verify_firebase_id_token", Mock(side_effect=error))
    monkeypatch.setattr(identity, "ensure_user", ensure)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(identity.resolve_app_user_id(None, "opaque-token", "", "", ""))
    assert exc.value.status_code == status
    ensure.assert_not_awaited()


def test_restricted_account_fails_closed(monkeypatch):
    import asyncio

    monkeypatch.setattr(identity, "verify_firebase_id_token", Mock(return_value={"uid": "locked"}))
    monkeypatch.setattr(identity, "ensure_user", AsyncMock(side_effect=PermissionError("locked")))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(identity.resolve_app_user_id(None, "opaque-token", "", "", ""))
    assert exc.value.status_code == 403
