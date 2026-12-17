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
