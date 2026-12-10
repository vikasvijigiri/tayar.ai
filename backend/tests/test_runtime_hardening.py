import asyncio

from fastapi.testclient import TestClient

from app import main
from app.resilience import safe_get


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
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert response.headers["X-Frame-Options"] == "DENY"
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


def test_safe_get_retries_transient_status_with_bounded_exponential_backoff():
    class FakeResponse:
        def __init__(self, status_code, headers=None):
            self.status_code = status_code
            self.headers = headers or {}
            self.closed = False

        async def aclose(self):
            self.closed = True

    class FakeClient:
        def __init__(self):
            self.responses = [FakeResponse(503), FakeResponse(502), FakeResponse(200)]
            self.calls = 0

        async def get(self, url, **kwargs):
            self.calls += 1
            return self.responses.pop(0)

    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    client = FakeClient()
    first_response, second_response = client.responses[:2]
    response = asyncio.run(
        safe_get(client, "https://upstream.example/read", sleep=fake_sleep, jitter=lambda low, high: 1.0)
    )
    assert response.status_code == 200
    assert client.calls == 3
    assert first_response.closed and second_response.closed
    assert delays == [0.15, 0.3]


def test_safe_get_retries_transient_network_error_then_succeeds():
    class FakeResponse:
        status_code = 200
        headers = {}

    class FakeClient:
        def __init__(self):
            self.calls = 0

        async def get(self, url, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise main.httpx.ConnectError("temporary connection failure")
            return FakeResponse()

    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    client = FakeClient()
    response = asyncio.run(
        safe_get(client, "https://upstream.example/read", sleep=fake_sleep, jitter=lambda low, high: 1.0)
    )
    assert response.status_code == 200
    assert client.calls == 2
    assert delays == [0.15]


def test_safe_get_does_not_retry_non_transient_or_long_retry_after_responses():
    class FakeResponse:
        def __init__(self, status_code, headers=None):
            self.status_code = status_code
            self.headers = headers or {}
            self.closed = False

        async def aclose(self):
            self.closed = True

    class FakeClient:
        def __init__(self, response):
            self.response = response
            self.calls = 0

        async def get(self, url, **kwargs):
            self.calls += 1
            return self.response

    unauthorized = FakeClient(FakeResponse(401))
    response = asyncio.run(safe_get(unauthorized, "https://upstream.example/read"))
    assert response.status_code == 401
    assert unauthorized.calls == 1

    throttled = FakeClient(FakeResponse(429, {"Retry-After": "30"}))
    response = asyncio.run(safe_get(throttled, "https://upstream.example/read"))
    assert response.status_code == 429
    assert throttled.calls == 1
    assert response.closed is False


def test_safe_get_rejects_unbounded_attempt_configuration():
    class FakeClient:
        async def get(self, url, **kwargs):
            raise AssertionError("client must not be called")

    try:
        asyncio.run(safe_get(FakeClient(), "https://upstream.example/read", max_attempts=10))
    except ValueError as exc:
        assert "between 1 and 3" in str(exc)
    else:
        raise AssertionError("expected bounded retry validation")


def test_safe_get_enforces_total_time_budget():
    class FakeClient:
        def __init__(self):
            self.calls = 0

        async def get(self, url, **kwargs):
            self.calls += 1
            await asyncio.sleep(0.1)
            raise AssertionError("request should be cancelled by the total deadline")

    client = FakeClient()
    try:
        asyncio.run(
            safe_get(
                client,
                "https://upstream.example/read",
                max_elapsed_seconds=0.01,
                sleep=lambda delay: asyncio.sleep(0),
            )
        )
    except asyncio.TimeoutError:
        pass
    else:
        raise AssertionError("expected total request deadline to be enforced")
    assert client.calls == 1



def test_retry_after_parser_handles_seconds_http_dates_and_invalid_values():
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    from app.resilience import _retry_after_seconds

    assert _retry_after_seconds("1.25") == 1.25
    future = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=2), usegmt=True)
    parsed = _retry_after_seconds(future)
    assert parsed is not None and 0 < parsed <= 3
    assert _retry_after_seconds("not-a-date") is None
    assert _retry_after_seconds(None) is None


def test_safe_get_returns_open_response_when_retry_would_exceed_deadline():
    class FakeResponse:
        status_code = 503
        headers = {}
        closed = False

        async def aclose(self):
            self.closed = True

    class FakeClient:
        def __init__(self):
            self.calls = 0
            self.response = FakeResponse()

        async def get(self, url, **kwargs):
            self.calls += 1
            return self.response

    client = FakeClient()
    response = asyncio.run(
        safe_get(
            client,
            "https://upstream.example/read",
            max_elapsed_seconds=0.01,
            jitter=lambda low, high: 1.0,
        )
    )
    assert response.status_code == 503
    assert response.closed is False
    assert client.calls == 1


def test_safe_get_rejects_invalid_delay_and_deadline_values():
    class FakeClient:
        async def get(self, url, **kwargs):
            raise AssertionError("client must not be called")

    for kwargs in (
        {"base_delay_seconds": -0.1},
        {"max_delay_seconds": -0.1},
        {"max_elapsed_seconds": 0},
    ):
        try:
            asyncio.run(safe_get(FakeClient(), "https://upstream.example/read", **kwargs))
        except ValueError as exc:
            assert "retry delays" in str(exc)
        else:
            raise AssertionError("expected invalid retry configuration to be rejected")


def test_ai_circuit_trips_only_for_transient_upstream_failures():
    request = main.httpx.Request("POST", "https://provider.example/v1/chat/completions")

    def status_error(status_code):
        response = main.httpx.Response(status_code, request=request)
        return main.httpx.HTTPStatusError(
            "provider response",
            request=request,
            response=response,
        )

    assert main._should_trip_ai_circuit(status_error(429))
    assert main._should_trip_ai_circuit(status_error(503))
    assert not main._should_trip_ai_circuit(status_error(400))
    assert not main._should_trip_ai_circuit(status_error(401))
    assert not main._should_trip_ai_circuit(status_error(403))
    assert main._should_trip_ai_circuit(main.httpx.ConnectTimeout("upstream timeout"))
    assert not main._should_trip_ai_circuit(RuntimeError("invalid provider payload"))


def test_app_lifespan_initializes_and_closes_optional_redis(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.closed = False

        async def ping(self):
            return True

        async def aclose(self):
            self.closed = True

    client = FakeRedis()
    monkeypatch.setenv("REDIS_URL", "redis://redis.test:6379/0")
    monkeypatch.setenv("REDIS_NAMESPACE", "tayar:test:v1")
    monkeypatch.setattr(main.Redis, "from_url", lambda *args, **kwargs: client)

    async def exercise():
        async with main.lifespan(main.app):
            assert main._redis_coordination is not None
            assert main._redis_coordination.client is client
        assert main._redis_coordination is None
        assert client.closed

    asyncio.run(exercise())


def test_app_lifespan_fails_closed_when_configured_redis_is_unavailable(monkeypatch):
    class UnavailableRedis:
        closed = False

        async def ping(self):
            raise main.RedisError("redis unavailable")

        async def aclose(self):
            self.closed = True

    client = UnavailableRedis()
    monkeypatch.setenv("REDIS_URL", "redis://redis.test:6379/0")
    monkeypatch.setattr(main.Redis, "from_url", lambda *args, **kwargs: client)

    async def exercise():
        try:
            async with main.lifespan(main.app):
                raise AssertionError("Startup must not continue without configured Redis.")
        except main.RedisError:
            pass
        assert main._redis_coordination is None
        assert client.closed

    asyncio.run(exercise())
