from contextlib import asynccontextmanager

import httpx
from fastapi.testclient import TestClient

from app import main

A = "11111111-1111-4111-8111-111111111111"
B = "22222222-2222-4222-8222-222222222222"


def test_two_learner_summary_isolation(monkeypatch):
    for key, value in {"SUPABASE_URL": "https://db.example", "SUPABASE_ANON_KEY": "anon",
                       "SUPABASE_SERVICE_ROLE_KEY": "service"}.items():
        monkeypatch.setenv(key, value)

    async def resolve(client, token, *args):
        return {"token-a": A, "token-b": B}[token]

    monkeypatch.setattr(main, "resolve_app_user_id", resolve)
    seen = []

    def handler(request):
        assert request.url.path == "/rest/v1/attempts"
        owner = request.url.params["user_id"]
        seen.append(owner)
        assert owner in ("eq." + A, "eq." + B)
        return httpx.Response(200, json=[])

    @asynccontextmanager
    async def pool(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            yield client

    monkeypatch.setattr(main, "pooled_http_client", pool)
    with TestClient(main.app) as client:
        for token, other in [("token-a", B), ("token-b", A)]:
            response = client.get("/v1/attempts/summary", params={"user_id": other},
                                  headers={"Authorization": "Bearer " + token})
            assert response.status_code == 200
            body = response.json()
            assert body["total_attempts"] == 0
            assert body["overall_accuracy_pct"] is None
            assert body["exam_id"] == "rrb_ntpc"
            assert other not in response.text
    assert seen == ["eq." + A, "eq." + B]
