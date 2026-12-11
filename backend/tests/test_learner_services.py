import httpx
import pytest
from fastapi.testclient import TestClient

from app import main

OWNER = "11111111-1111-4111-8111-111111111111"
SESSION = "33333333-3333-4333-8333-333333333333"
QUESTION = "44444444-4444-4444-8444-444444444444"


@pytest.fixture
def learner_client(monkeypatch):
    monkeypatch.setenv("LEARNER_SERVICES_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_URL", "https://db.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "test-anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service")
    monkeypatch.delenv("FIREBASE_AUTH_ENABLED", raising=False)
    calls = []
    responses = []

    def upstream(request):
        if request.url.path == "/auth/v1/user":
            return httpx.Response(200, json={"id": OWNER})
        calls.append(request)
        return responses.pop(0)

    with TestClient(main.app) as client:
        main._HTTP_CLIENTS.clear()
        main._HTTP_CLIENTS[12.0] = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
        client.headers.update({"Authorization": "Bearer learner", "Idempotency-Key": SESSION})
        yield client, calls, responses


def test_learner_services_disabled_by_default(monkeypatch):
    monkeypatch.delenv("LEARNER_SERVICES_ENABLED", raising=False)
    assert TestClient(main.app).get("/v1/practice-sessions").status_code == 404


def test_create_session_uses_verified_owner_and_rejects_mass_assignment(learner_client):
    import json

    client, calls, responses = learner_client
    response = client.post("/v1/practice-sessions", json={"user_id": "other"})
    assert response.status_code == 422
    assert calls == []
    responses.append(httpx.Response(200, json={"id": SESSION}))
    response = client.post("/v1/practice-sessions", json={"count": 10})
    assert response.status_code == 201
    body = json.loads(calls[0].content)
    assert body["p_user_id"] == OWNER
    assert body["p_session_id"] == SESSION
    assert calls[0].url.path.endswith("/rpc/create_practice_session")


def test_other_users_session_returns_404_before_question_lookup(learner_client):
    client, calls, responses = learner_client
    responses.append(httpx.Response(200, json=[]))
    response = client.get(f"/v1/practice-sessions/{SESSION}?user_id=other")
    assert response.status_code == 404
    assert len(calls) == 1
    assert calls[0].url.params["user_id"] == f"eq.{OWNER}"


def test_resumed_session_does_not_expose_answer_material(learner_client):
    client, calls, responses = learner_client
    responses.extend([
        httpx.Response(200, json=[{"id": SESSION, "question_ids": [QUESTION]}]),
        httpx.Response(200, json=[{"id": QUESTION, "exam_id": "rrb_ntpc", "question_text": "test",
                                 "options": ["a", "b", "c", "d"], "source_document": "test.pdf",
                                 "source_page": "1", "answer_key": "A", "solution_steps": ["secret"]}]),
        httpx.Response(200, json=[]),
    ])
    response = client.get(f"/v1/practice-sessions/{SESSION}")
    assert response.status_code == 200
    assert "answer_key" not in response.text
    assert "solution_steps" not in response.text
    assert calls[-1].url.params["attempts.user_id"] == f"eq.{OWNER}"


@pytest.mark.parametrize(("code", "expected"), [("23505", 409), ("23514", 409), ("P0002", 404), ("other", 503)])
def test_session_submission_maps_database_failures_without_leaking_details(learner_client, code, expected):
    client, _, responses = learner_client
    responses.append(httpx.Response(400, json={"code": code, "message": "secret database detail"}))
    response = client.post(f"/v1/practice-sessions/{SESSION}/answers",
                           json={"question_id": QUESTION, "answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == expected
    assert "secret" not in response.text
    assert "no-store" in response.headers["Cache-Control"]


def test_export_is_owner_scoped_paginated_and_allowlisted(learner_client):
    client, calls, responses = learner_client
    responses.append(httpx.Response(200, json=[{"id": "a", "secret": "never-export"}, {"id": "b"}]))
    response = client.get("/v1/me/export?limit=1&user_id=other")
    assert response.status_code == 200
    assert response.json()["next_offset"] == 1
    assert len(response.json()["records"]) == 1
    assert "never-export" not in response.text
    assert calls[0].url.params["user_id"] == f"eq.{OWNER}"


@pytest.mark.parametrize("path", ["/v1/practice-sessions", "/v1/revision/due", "/v1/me/export"])
def test_new_services_reject_anonymous_clients(monkeypatch, path):
    monkeypatch.setenv("LEARNER_SERVICES_ENABLED", "true")
    response = TestClient(main.app).get(path)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
