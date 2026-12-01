# ruff: noqa: I001
import pytest
from fastapi.testclient import TestClient

from app import main


QUESTION_ID = "00000000-0000-0000-0000-000000000001"
IDEMPOTENCY_KEY = "00000000-0000-4000-8000-000000000001"


@pytest.fixture(autouse=True)
def isolate_outbound_http_pool_for_fake_clients():
    # Ensure these tests exercise the patched HTTPX client, not a cached real pool
    # created by another test module.
    main._HTTP_CLIENTS.clear()
    yield
    main._HTTP_CLIENTS.clear()


@pytest.mark.parametrize(
    ("existing_attempt", "expected_status", "expected_detail"),
    [
        (
            {
                "idempotency_key": IDEMPOTENCY_KEY,
                "question_id": QUESTION_ID,
                "is_correct": True,
                "answer_given": "B",
                "elapsed_ms": 4200,
                "confidence": 4,
            },
            200,
            None,
        ),
        (
            {
                "idempotency_key": IDEMPOTENCY_KEY,
                "question_id": QUESTION_ID,
                "is_correct": False,
                "answer_given": "A",
                "elapsed_ms": 4200,
                "confidence": 4,
            },
            409,
            "Idempotency-Key was already used for a different answer.",
        ),
    ],
)
def test_answer_duplicate_insert_returns_original_or_conflict(
    monkeypatch, existing_attempt, expected_status, expected_detail
):
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-anon-test-key")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-test-key")
    writes = []
    fallback_reads = []

    class FakeResponse:
        def __init__(self, body, status_code=200):
            self.body = body
            self.status_code = status_code
            self.content = b"[]" if isinstance(body, list) else b"{}"

        def json(self):
            return self.body

        def raise_for_status(self):
            if self.status_code >= 400:
                raise main.httpx.HTTPStatusError(
                    "fake error",
                    request=main.httpx.Request("GET", "https://supabase.example/test"),
                    response=main.httpx.Response(self.status_code),
                )

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def get(self, url, params=None, headers=None):
            if url.endswith("/auth/v1/user"):
                return FakeResponse({"id": "user-123"})
            if url.endswith("/rest/v1/questions"):
                return FakeResponse([{
                    "id": QUESTION_ID,
                    "answer_key": "B",
                    "solution_steps": ["Use the verified method"],
                    "source_document": "verified.pdf",
                    "source_page": "12",
                }])
            assert url.endswith("/rest/v1/attempts")
            fallback_reads.append({"params": params, "headers": headers})
            return FakeResponse([existing_attempt])

        async def post(self, url, params=None, headers=None, json=None):
            writes.append({"url": url, "params": params, "headers": headers, "json": json})
            return FakeResponse([], status_code=201)

    monkeypatch.setattr(main.httpx, "AsyncClient", FakeAsyncClient)
    response = TestClient(main.app).post(
        f"/v1/questions/{QUESTION_ID}/answer",
        headers={
            "Authorization": "Bearer user-token",
            "Idempotency-Key": IDEMPOTENCY_KEY,
        },
        json={"answer_given": "B", "elapsed_ms": 4200, "confidence": 4},
    )

    assert len(writes) == 1
    assert writes[0]["params"] == {"on_conflict": "user_id,idempotency_key"}
    assert writes[0]["headers"]["Prefer"] == "resolution=ignore-duplicates,return=representation"
    assert len(fallback_reads) == 1
    assert fallback_reads[0]["params"]["user_id"] == "eq.user-123"
    assert fallback_reads[0]["params"]["idempotency_key"] == f"eq.{IDEMPOTENCY_KEY}"
    assert response.status_code == expected_status
    if expected_detail:
        assert response.json()["detail"] == expected_detail
    else:
        assert response.json()["saved"] is True
        assert response.json()["is_correct"] is True


def test_answer_duplicate_insert_fails_safely_when_original_cannot_be_read(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-anon-test-key")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-test-key")

    class FakeResponse:
        status_code = 200
        content = b"[]"

        def __init__(self, body):
            self.body = body

        def json(self):
            return self.body

        def raise_for_status(self):
            return None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def get(self, url, params=None, headers=None):
            if url.endswith("/auth/v1/user"):
                return FakeResponse({"id": "user-123"})
            if url.endswith("/rest/v1/questions"):
                return FakeResponse([{
                    "id": QUESTION_ID,
                    "answer_key": "B",
                    "solution_steps": [],
                    "source_document": "verified.pdf",
                    "source_page": "12",
                }])
            return FakeResponse([])

        async def post(self, *args, **kwargs):
            return FakeResponse([])

    monkeypatch.setattr(main.httpx, "AsyncClient", FakeAsyncClient)
    response = TestClient(main.app).post(
        f"/v1/questions/{QUESTION_ID}/answer",
        headers={
            "Authorization": "Bearer user-token",
            "Idempotency-Key": IDEMPOTENCY_KEY,
        },
        json={"answer_given": "B", "elapsed_ms": 4200},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Attempt save could not be confirmed; retry safely."
