import asyncio

from fastapi.testclient import TestClient

from app import main


def test_outbound_http_pool_reuses_clients_and_closes_all(monkeypatch):
    created = []

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.is_closed = False
            created.append(self)

        async def aclose(self):
            self.is_closed = True

    monkeypatch.setattr(main.httpx, "AsyncClient", FakeAsyncClient)
    main._HTTP_CLIENTS.clear()

    async def exercise():
        async with main.pooled_http_client(7.0) as first:
            async with main.pooled_http_client(7.0) as second:
                assert first is second
            async with main.pooled_http_client(3.0) as short_timeout:
                assert short_timeout is not first
        assert len(created) == 2
        assert created[0].kwargs["limits"].max_connections == main.HTTP_MAX_CONNECTIONS
        assert created[0].kwargs["limits"].max_keepalive_connections == main.HTTP_MAX_KEEPALIVE
        await main.close_outbound_http_pools()
        assert all(client.is_closed for client in created)

    asyncio.run(exercise())


def test_api_admission_returns_retryable_503_when_capacity_is_exhausted(monkeypatch):
    original_semaphore = main._api_admission
    main._api_admission = asyncio.Semaphore(0)
    monkeypatch.setattr(main, "API_ADMISSION_TIMEOUT", 0.01)
    try:
        response = TestClient(main.app).get("/v1/config")
        assert response.status_code == 503
        assert response.headers["Retry-After"] == "1"
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json()["detail"] == "Service is at capacity. Retry shortly."
        assert response.json()["request_id"]
    finally:
        main._api_admission = original_semaphore


def test_health_endpoint_bypasses_api_admission_when_capacity_is_exhausted():
    original_semaphore = main._api_admission
    main._api_admission = asyncio.Semaphore(0)
    try:
        response = TestClient(main.app).get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
    finally:
        main._api_admission = original_semaphore
