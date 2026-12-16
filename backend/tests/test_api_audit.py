import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main


def test_answer_survives_real_httpx_json_encoding(monkeypatch):
    """A dictionary-accepting fake client misses non-JSON UUID values."""
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "test-anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service")
    monkeypatch.delenv("FIREBASE_AUTH_ENABLED", raising=False)
    question_id = "00000000-0000-0000-0000-000000000001"
    writes = []

    def upstream(request):
        if request.url.path == "/auth/v1/user":
            return httpx.Response(200, json={"id": "test-user"})
        if request.url.path == "/rest/v1/questions":
            return httpx.Response(200, json=[{
                "id": question_id, "answer_key": "B", "solution_steps": [],
                "source_document": "verified.pdf", "source_page": "12",
            }])
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/attempts"
        payload = json.loads(request.content)
        writes.append(payload)
        return httpx.Response(201, json=[payload])

    with TestClient(main.app) as client:
        main._HTTP_CLIENTS.clear()
        main._HTTP_CLIENTS[12.0] = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
        response = client.post(
            f"/v1/questions/{question_id}/answer",
            headers={"Authorization": "Bearer test-token",
                     "Idempotency-Key": "00000000-0000-4000-8000-000000000001"},
            json={"answer_given": "B", "elapsed_ms": 1000},
        )
    assert response.status_code == 200
    assert response.json()["saved"] is True
    assert writes[0]["question_id"] == question_id


@pytest.mark.parametrize("path", ["/v1/attempts/history", "/v1/attempts/summary", "/v1/today"])
def test_unauthenticated_response_has_bearer_challenge(path):
    response = TestClient(main.app).get(path)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert "no-store" in response.headers["Cache-Control"]


def test_config_errors_are_not_publicly_cacheable():
    response = TestClient(main.app).post("/v1/config")
    assert response.status_code == 405
    assert response.headers["Cache-Control"] == "no-store"


def test_browser_clients_can_read_diagnostic_headers():
    response = TestClient(main.app).get(
        "/v1/attempts/history", headers={"Origin": main.origins[0]},
    )
    assert response.status_code == 401
    exposed = response.headers["Access-Control-Expose-Headers"]
    assert "X-Request-ID" in exposed
    assert "Retry-After" in exposed
    assert "WWW-Authenticate" in exposed


def test_overload_metrics_do_not_record_arbitrary_paths(monkeypatch):
    monkeypatch.setattr(main, "_api_admission", asyncio.Semaphore(0))
    monkeypatch.setattr(main, "API_ADMISSION_TIMEOUT", 0.001)
    labels = []

    class Metric:
        def labels(self, *values):
            labels.append(values)
            return self

        def inc(self):
            pass

    monkeypatch.setattr(main, "API_ADMISSION_REJECTIONS", Metric())
    # Keep all requests on one ASGI event loop, matching a running server.
    with TestClient(main.app) as client:
        for suffix in ("one", "two"):
            assert client.get(f"/unknown-{suffix}").status_code == 503
        assert client.post(
            "/v1/questions/00000000-0000-0000-0000-000000000001/answer",
        ).status_code == 503
    assert labels == [
        ("GET", "unmatched"), ("GET", "unmatched"),
        ("POST", "/v1/questions/{question_id}/answer"),
    ]
