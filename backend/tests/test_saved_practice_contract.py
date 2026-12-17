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


def test_export_projection_does_not_expose_internal_fields():
    from app.learner import public_export_record

    result = public_export_record("attempts", {"id": "a", "user_id": "private", "internal": True, "is_correct": True})
    assert result["id"] == "a"
    assert result["is_correct"] is True
    assert "user_id" not in result
    assert "internal" not in result
