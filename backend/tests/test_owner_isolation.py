from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize("endpoint", ["/v1/attempts/history", "/v1/attempts/summary", "/v1/questions"])
def test_private_reads_derive_owner_from_verified_token_not_query(monkeypatch, endpoint):
    identities = {"token-a": "learner-a", "token-b": "learner-b"}
    seen = []
    async def resolve(client, token, *args):
        if token not in identities:
            raise HTTPException(401, "Invalid token")
        seen.append(identities[token])
        return identities[token]

    monkeypatch.setattr(main, "resolve_app_user_id", resolve)
    attempts = AsyncMock(return_value=[])
    monkeypatch.setattr(main, "list_attempts", attempts)
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=0))
    with TestClient(main.app) as client:
        for token, owner in identities.items():
            response = client.get(endpoint + "?user_id=attacker-chosen-id", headers={"Authorization": "Bearer " + token})
            assert response.status_code == 200
            assert seen[-1] == owner
            if endpoint != "/v1/questions":
                assert attempts.await_args.kwargs["user_id"] == owner
        before = attempts.await_count
        assert client.get(endpoint, headers={"Authorization": "Bearer forged"}).status_code == 401
        assert attempts.await_count == before
