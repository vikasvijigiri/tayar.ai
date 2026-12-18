from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import main

QUESTION_ID = "00000000-0000-0000-0000-000000000001"
IDEMPOTENCY_KEY = "00000000-0000-4000-8000-000000000001"


@pytest.mark.parametrize("conflict,expected_status", [(False, 200), (True, 409)])
def test_answer_duplicate_insert_returns_original_or_conflict(monkeypatch, conflict, expected_status):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"id": QUESTION_ID, "answer_key": "B", "solution_steps": [], "source_document": "verified.pdf", "source_page": "12"}))
    save = AsyncMock(side_effect=ValueError("private") if conflict else None, return_value=({"is_correct": True}, False))
    monkeypatch.setattr(main, "save_attempt", save)
    response = TestClient(main.app).post(f"/v1/questions/{QUESTION_ID}/answer", headers={"Authorization": "Bearer user-token", "Idempotency-Key": IDEMPOTENCY_KEY}, json={"answer_given": "B", "elapsed_ms": 4200, "confidence": 4})
    assert response.status_code == expected_status
    save.assert_awaited_once_with(user_id="user-123", question_id=QUESTION_ID, idempotency_key=IDEMPOTENCY_KEY, answer_given="B", is_correct=True, elapsed_ms=4200, confidence=4)
    if conflict:
        assert response.json()["detail"] == "Idempotency-Key was already used for a different answer."
    else:
        assert response.json()["saved"] is True
        assert response.json()["is_correct"] is True


def test_answer_duplicate_insert_fails_safely_when_original_cannot_be_read(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"answer_key": "B"}))
    monkeypatch.setattr(main, "save_attempt", AsyncMock(side_effect=RuntimeError("private")))
    response = TestClient(main.app).post(f"/v1/questions/{QUESTION_ID}/answer", headers={"Authorization": "Bearer user-token", "Idempotency-Key": IDEMPOTENCY_KEY}, json={"answer_given": "B", "elapsed_ms": 4200})
    assert response.status_code == 503
    assert response.json()["detail"] == "Attempt save could not be confirmed; retry safely."
