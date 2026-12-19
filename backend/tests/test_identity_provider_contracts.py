"""Fail-closed identity provider contract regressions."""
import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

from app import identity


@pytest.mark.parametrize(("payload", "status"), [
    ([], 401), ({}, 401), ({"id": ""}, 401), ({"id": 42}, 401),
])
def test_legacy_subject_validation(monkeypatch, payload, status):
    monkeypatch.setattr(identity, "safe_get", AsyncMock(return_value=httpx.Response(200, json=payload, request=httpx.Request("GET", "https://example.invalid"))))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(identity.verify_legacy_supabase_user(None, "token", "https://example.invalid", "key"))
    assert exc.value.status_code == status


@pytest.mark.parametrize(("payload", "status"), [
    ([], 403), ({}, 502), ([{}], 502),
    ([{"app_user_id": "invalid"}], 502), ([{}, {}], 502),
])
def test_identity_mapping_rejects_invalid_rows(monkeypatch, payload, status):
    response = httpx.Response(200, json=payload, request=httpx.Request("GET", "https://example.invalid"))
    monkeypatch.setattr(identity, "safe_get", AsyncMock(return_value=response))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(identity.lookup_app_user_id(None, "https://example.invalid", "key", "firebase", "subject"))
    assert exc.value.status_code == status


@pytest.mark.parametrize(("payload", "status"), [
    ([], 503), ({}, 503), ([{}, {}], 503), ([None], 503),
    ([{}], 403), ([{"access_state": "deleted"}], 403),
    ([{"access_state": "active"}], None),
])
def test_account_access_fails_closed(monkeypatch, payload, status):
    monkeypatch.setenv("ACCOUNT_ACCESS_ENFORCED", "true")
    response = httpx.Response(200, json=payload, request=httpx.Request("GET", "https://example.invalid"))
    monkeypatch.setattr(identity, "safe_get", AsyncMock(return_value=response))
    call = identity.require_active_learner(None, "https://example.invalid", "key", "owner")
    if status is None:
        asyncio.run(call)
    else:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(call)
        assert exc.value.status_code == status
