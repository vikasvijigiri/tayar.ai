import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.identity import require_active_learner


@pytest.mark.parametrize("rows,status", [
    ([{"access_state": "active"}], None),
    ([{"access_state": "suspended"}], 403),
    ([{"access_state": "deletion_pending"}], 403),
    ([{"access_state": "recovery_review"}], 403),
    ([{"access_state": "deleted"}], 403),
    ([{}], 403),
    ([], 503),
    ([{}, {}], 503),
    (None, 503),
])
def test_access_state(monkeypatch, rows, status):
    monkeypatch.setenv("ACCOUNT_ACCESS_ENFORCED", "true")

    def handler(request):
        assert request.url.path == "/rest/v1/app_users"
        assert request.url.params["id"] == "eq.learner"
        return httpx.Response(200, json=rows)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await require_active_learner(client, "https://db.example", "service", "learner")

    if status is None:
        asyncio.run(run())
    else:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(run())
        assert exc.value.status_code == status
