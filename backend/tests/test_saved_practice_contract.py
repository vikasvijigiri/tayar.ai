from datetime import datetime, timedelta, timezone

from app.firestore_backend import due_question_ids, public_session_question


def test_saved_question_projection_never_returns_grading_material():
    assert public_session_question({"id": "q", "question_text": "test", "answer_key": "A",
                                    "solution_steps": ["secret"], "internal": True}) == {
        "id": "q", "question_text": "test",
    }


def test_revision_only_latest_incorrect_answers_at_least_one_day_old():
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=2)
    rows = [
        {"question_id": "corrected", "is_correct": True, "created_at": now},
        {"question_id": "fresh", "is_correct": False, "created_at": now},
        {"question_id": "corrected", "is_correct": False, "created_at": old},
        {"question_id": "due", "is_correct": False, "created_at": old},
        {"question_id": "due", "is_correct": False, "created_at": old},
    ]
    assert due_question_ids(rows, now) == ["due"]


def test_firestore_export_projects_only_learner_fields(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from app import firestore_backend
    from app.learner import Learner, export_data

    attempts = AsyncMock(return_value=[{"id": "attempt", "question_id": "question",
                                       "session_id": "session", "user_id": "internal",
                                       "answer_key": "A", "private_metadata": "secret"}])
    sessions = AsyncMock(return_value=[{"id": "session", "question_ids": ["question"],
                                       "requested_count": 10, "user_id": "internal",
                                       "private_metadata": "secret"}])
    monkeypatch.setattr(firestore_backend, "list_attempts", attempts)
    monkeypatch.setattr(firestore_backend, "list_practice_sessions", sessions)
    ctx = Learner("learner", "", {}, None, True)
    attempt_export = asyncio.run(export_data("attempts", 1, 4, ctx))
    session_export = asyncio.run(export_data("practice_sessions", 1, 4, ctx))
    assert set(attempt_export["records"][0]) == {"id", "question_id", "answer_given", "is_correct",
                                                 "elapsed_ms", "confidence", "created_at", "session_id"}
    assert attempt_export["records"][0]["session_id"] == "session"
    assert set(session_export["records"][0]) == {"id", "exam_id", "mode", "question_ids",
                                                 "created_at", "expires_at", "completed_at"}
    assert attempt_export["next_offset"] == session_export["next_offset"] == 5
    attempts.assert_awaited_once_with(user_id="learner", limit=1, offset=4)
    sessions.assert_awaited_once_with(user_id="learner", limit=1, offset=4)
