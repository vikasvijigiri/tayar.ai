"""API edge regressions for current Firestore-only runtime paths."""
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import main

UID = "learner-a"
TOKEN = {"Authorization": "Bearer fixture-token"}
QUESTION = "33333333-3333-4333-8333-333333333333"
PUBLIC = {
    "id": QUESTION, "exam_id": "rrb_ntpc", "topic_id": "math",
    "question_text": "2+2?", "options": ["3", "4", "5", "6"],
    "source_document": "fixture.pdf", "source_page": 1, "answer_key": "B",
}
ATTEMPT = {"question_id": QUESTION, "is_correct": False, "elapsed_ms": 1000}


@pytest.fixture
def client(monkeypatch):
    verify = AsyncMock(return_value=UID)
    monkeypatch.setattr(main, "resolve_app_user_id", verify)
    return TestClient(main.app)


@pytest.mark.parametrize("rows,count,offset", [
    ([PUBLIC], 0, 0), ([], 2, 1), ([PUBLIC], 1, 2), ([None], 1, 0),
    ({"records": [PUBLIC]}, 1, 0), ([], False, 0), ([], -1, 0),
])
def test_published_question_page_fails_closed_on_bad_counts_or_shapes(client, monkeypatch, rows, count, offset):
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=rows))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=count))
    response = client.get(f"/v1/questions?offset={offset}")
    assert response.status_code == 502
    assert "answer_key" not in response.text


def test_question_page_empty_at_end_is_valid(client, monkeypatch):
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=3))
    response = client.get("/v1/questions?offset=3")
    assert response.status_code == 200
    assert response.json()["questions"] == []
    assert response.json()["total_count"] == 3


@pytest.mark.parametrize("focused_count,focused_rows", [
    (True, [PUBLIC]), (None, [PUBLIC]), (-1, [PUBLIC]),
    (20, [None]), (20, []), (20, [{**PUBLIC, "topic_id": "wrong-algebra"}]),
])
def test_adaptive_page_validates_topic_count_and_membership(client, monkeypatch, focused_count, focused_rows):
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(side_effect=[[PUBLIC], focused_rows]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(side_effect=[20, focused_count]))
    monkeypatch.setattr(main, "list_attempts", AsyncMock(return_value=[ATTEMPT] * 3))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value=PUBLIC))
    response = client.get("/v1/questions?limit=2", headers=TOKEN)
    assert response.status_code == 502
    assert "answer_key" not in response.text


@pytest.mark.parametrize("path", ["/v1/attempts/summary", "/v1/attempts/history", "/v1/questions"])
@pytest.mark.parametrize("rows", [None, {}, [None], [{**ATTEMPT, "questions": {"topics": ["invalid"]}}]])
def test_attempt_rows_invalid_container_never_produces_unhandled_500(client, monkeypatch, path, rows):
    monkeypatch.setattr(main, "list_attempts", AsyncMock(return_value=rows))
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[PUBLIC]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=1))
    response = client.get(path, headers=TOKEN)
    assert response.status_code == 502
    assert "invalid" in response.json()["detail"].lower()


@pytest.mark.parametrize("path", ["/v1/attempts/summary", "/v1/attempts/history", "/v1/questions"])
def test_attempt_service_error_is_sanitized(client, monkeypatch, path):
    monkeypatch.setattr(main, "list_attempts", AsyncMock(side_effect=RuntimeError("private diagnostic")))
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[PUBLIC]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=1))
    response = client.get(path, headers=TOKEN)
    assert response.status_code == 503
    assert "private diagnostic" not in response.text


@pytest.mark.parametrize("value", [{}, "", 0, False, [None]])
def test_hint_rejects_malformed_stored_steps_even_when_falsey(client, monkeypatch, value):
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={**PUBLIC, "solution_steps": value}))
    completion = AsyncMock()
    monkeypatch.setattr(main, "provider_completion", completion)
    response = client.post("/v1/ai/hint", headers=TOKEN, json={"question_id": QUESTION, "hint_level": "nudge"})
    assert response.status_code == 502
    completion.assert_not_awaited()


def test_permission_revocation_during_answer_is_not_replayed(client, monkeypatch):
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value=PUBLIC))
    save = AsyncMock(side_effect=PermissionError("private diagnostic"))
    monkeypatch.setattr(main, "save_attempt", save)
    response = client.post(f"/v1/questions/{QUESTION}/answer", headers={
        **TOKEN, "Idempotency-Key": "44444444-4444-4444-8444-444444444444",
    }, json={"answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == 403
    save.assert_awaited_once()
    assert "private diagnostic" not in response.text
