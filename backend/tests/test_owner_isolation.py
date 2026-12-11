import httpx
import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize("endpoint", [
    "/v1/attempts/history", "/v1/attempts/summary", "/v1/questions",
])
def test_private_reads_derive_owner_from_verified_token_not_query(monkeypatch, endpoint):
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "test-anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service")
    monkeypatch.delenv("FIREBASE_AUTH_ENABLED", raising=False)
    identities = {"Bearer token-a": "11111111-1111-4111-8111-111111111111",
                  "Bearer token-b": "22222222-2222-4222-8222-222222222222"}
    owner_reads = []

    def upstream(request):
        if request.url.path == "/auth/v1/user":
            subject = identities.get(request.headers.get("Authorization"))
            return httpx.Response(200, json={"id": subject}) if subject else httpx.Response(401)
        if request.url.path == "/rest/v1/attempts":
            owner_reads.append(request.url.params.get("user_id"))
            return httpx.Response(200, json=[])
        if request.url.path == "/rest/v1/questions":
            return httpx.Response(200, json=[], headers={"content-range": "*/0"})
        raise AssertionError("Unexpected upstream route")

    with TestClient(main.app) as client:
        main._HTTP_CLIENTS.clear()
        main._HTTP_CLIENTS[12.0] = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
        for bearer, owner in identities.items():
            response = client.get(endpoint + "?user_id=attacker-chosen-id",
                                  headers={"Authorization": bearer})
            assert response.status_code == 200
            assert owner_reads[-1] == f"eq.{owner}"
        before = list(owner_reads)
        assert client.get(endpoint, headers={"Authorization": "Bearer forged"}).status_code == 401
        assert owner_reads == before
