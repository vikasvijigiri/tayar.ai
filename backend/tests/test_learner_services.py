from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import firestore_backend, learner, main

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
    monkeypatch.setattr(learner, "resolve_app_user_id", AsyncMock(return_value=OWNER))
    with TestClient(main.app) as client:
        client.headers.update({"Authorization": "Bearer learner", "Idempotency-Key": SESSION})
        yield client, monkeypatch


def test_learner_services_disabled_by_default(monkeypatch):
    monkeypatch.delenv("LEARNER_SERVICES_ENABLED", raising=False)
    assert TestClient(main.app).get("/v1/practice-sessions").status_code == 404


def test_create_session_uses_verified_owner_and_rejects_mass_assignment(learner_client):
    client, monkeypatch = learner_client
    create = AsyncMock(return_value={"id": SESSION})
    monkeypatch.setattr(firestore_backend, "create_practice_session", create)
    assert client.post("/v1/practice-sessions", json={"user_id": "other"}).status_code == 422
    create.assert_not_awaited()
    assert client.post("/v1/practice-sessions", json={"count": 10}).status_code == 201
    create.assert_awaited_once_with(user_id=OWNER, session_id=SESSION, exam_id="rrb_ntpc", count=10, mode="practice")


def test_other_users_session_returns_404_before_question_lookup(learner_client):
    client, monkeypatch = learner_client
    get = AsyncMock(return_value=None)
    monkeypatch.setattr(firestore_backend, "get_practice_session", get)
    assert client.get(f"/v1/practice-sessions/{SESSION}?user_id=other").status_code == 404
    get.assert_awaited_once_with(user_id=OWNER, session_id=SESSION)


def test_resumed_session_does_not_expose_answer_material(learner_client):
    client, monkeypatch = learner_client
    get = AsyncMock(return_value={"id": SESSION, "questions": [{"id": QUESTION, "question_text": "test", "answer_key": "A", "solution_steps": ["secret"]}], "answers": [{"id": "a", "user_id": OWNER}]})
    monkeypatch.setattr(firestore_backend, "get_practice_session", get)
    response = client.get(f"/v1/practice-sessions/{SESSION}")
    assert response.status_code == 200
    assert "answer_key" not in response.text
    assert "solution_steps" not in response.text
    assert "user_id" not in response.text
    get.assert_awaited_once_with(user_id=OWNER, session_id=SESSION)


@pytest.mark.parametrize(("error", "expected"), [(ValueError, 409), (PermissionError, 403), (LookupError, 404), (RuntimeError, 503)])
def test_session_submission_maps_database_failures_without_leaking_details(learner_client, error, expected):
    client, monkeypatch = learner_client
    submit = AsyncMock(side_effect=error("secret database detail"))
    monkeypatch.setattr(firestore_backend, "submit_practice_answer", submit)
    response = client.post(f"/v1/practice-sessions/{SESSION}/answers", json={"question_id": QUESTION, "answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == expected
    assert "secret" not in response.text
    assert "no-store" in response.headers["Cache-Control"]
    assert submit.await_args.kwargs["user_id"] == OWNER


def test_export_is_owner_scoped_paginated_and_allowlisted(learner_client):
    client, monkeypatch = learner_client
    attempts = AsyncMock(return_value=[{"id": "a", "secret": "never-export"}])
    monkeypatch.setattr(firestore_backend, "list_attempts", attempts)
    response = client.get("/v1/me/export?limit=1&user_id=other")
    assert response.status_code == 200
    assert response.json()["next_offset"] == 1
    assert len(response.json()["records"]) == 1
    assert "never-export" not in response.text
    attempts.assert_awaited_once_with(user_id=OWNER, limit=1, offset=0)


@pytest.mark.parametrize("path", ["/v1/practice-sessions", "/v1/revision/due", "/v1/me/export"])
def test_new_services_reject_anonymous_clients(monkeypatch, path):
    monkeypatch.setenv("LEARNER_SERVICES_ENABLED", "true")
    response = TestClient(main.app).get(path)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
