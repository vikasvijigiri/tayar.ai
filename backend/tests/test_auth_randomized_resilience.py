import asyncio
import random
import string

import httpx
import pytest
from fastapi import HTTPException

from app import identity


@pytest.mark.parametrize("seed", range(10))
def test_malformed_mapping_never_resolves(monkeypatch, seed):
    rng = random.Random(seed)
    invalid = "invalid-" + "".join(rng.choices(string.ascii_letters + string.digits, k=64))
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(identity, "verify_firebase_id_token", lambda *a, **kw: {"uid": "verified"})

    async def run():
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json=[{"app_user_id": invalid}]))
        async with httpx.AsyncClient(transport=transport) as client:
            return await identity.resolve_app_user_id(client, "token", "https://db.example", "anon", "service")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(run())
    assert exc.value.status_code == 502
    assert exc.value.detail == "Firebase identity mapping is invalid."


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout])
def test_mapping_transport_failure_is_sanitized(monkeypatch, error):
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(identity, "verify_firebase_id_token", lambda *a, **kw: {"uid": "verified"})

    def handler(request):
        raise error("private upstream detail", request=request)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await identity.resolve_app_user_id(client, "token", "https://db.example", "anon", "service")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(run())
    assert exc.value.status_code == 503
    assert "private upstream detail" not in exc.value.detail
