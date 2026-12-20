from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import firestore_backend, main
from app.daily_learning import daily_learning_goal, daily_revision

NOW = datetime(2026, 12, 19, 2, tzinfo=timezone.utc)


def test_goal_uses_indian_midnight_and_distinct_days():
    rows = [{"created_at": NOW - timedelta(hours=1)},
            {"created_at": NOW - timedelta(hours=4)},
            {"created_at": NOW - timedelta(hours=8)},
            {"created_at": NOW - timedelta(days=2)},
            {"created_at": NOW + timedelta(days=1)},
            {"created_at": "invalid"}]
    assert daily_learning_goal(rows, NOW) == {
        "target_questions": 10, "completed_questions": 2, "progress_pct": 20,
        "streak_days": 3, "timezone": "Asia/Kolkata",
    }


def test_streak_still_current_yesterday_but_not_after_a_gap():
    assert daily_learning_goal([{"created_at": NOW - timedelta(days=1)}], NOW)["streak_days"] == 1
    assert daily_learning_goal([{"created_at": NOW - timedelta(days=2)}], NOW)["streak_days"] == 0
    assert daily_learning_goal([{"created_at": NOW}] * 15, NOW)["completed_questions"] == 10
    assert daily_learning_goal([{"created_at": NOW.replace(tzinfo=None)}], NOW)["completed_questions"] == 1
    with pytest.raises(ValueError):
        daily_learning_goal([], NOW, 0)


def test_revision_uses_latest_attempt_and_exact_due_time():
    old = NOW - timedelta(days=2)
    rows = [{"question_id": "fixed", "is_correct": True, "created_at": NOW},
            {"question_id": "due", "is_correct": False, "created_at": old},
            {"question_id": "fresh", "is_correct": False, "created_at": NOW},
            {"question_id": "fixed", "is_correct": False, "created_at": old},
            {"question_id": "due", "is_correct": False, "created_at": old},
            {"question_id": "bad", "is_correct": False, "created_at": None}]
    assert daily_revision(rows, NOW, True) == {
        "due_count": 1, "oldest_due_at": (old + timedelta(days=1)).isoformat(), "available": True,
    }
    assert daily_revision(rows, NOW, False)["due_count"] == 0


def test_today_api_is_owner_scoped_and_projects_real_activity(monkeypatch):
    now = datetime.now(timezone.utc)
    monkeypatch.setenv("LEARNER_SERVICES_ENABLED", "true")
    resolve = AsyncMock(return_value="owner")
    attempts = AsyncMock(return_value=[
        {"question_id": "q", "is_correct": False, "elapsed_ms": 100, "created_at": now},
        {"question_id": "old", "is_correct": False, "elapsed_ms": 100, "created_at": now - timedelta(days=2)},
        {"question_id": "other-exam", "is_correct": True, "elapsed_ms": 100, "created_at": now},
    ])
    async def question(qid):
        return {"id": qid, "exam_id": "ssc_cgl" if qid == "other-exam" else "rrb_ntpc",
                "topic_id": "math", "topic_name": "Math"}
    monkeypatch.setattr(main, "resolve_app_user_id", resolve)
    monkeypatch.setattr(main, "list_attempts", attempts)
    monkeypatch.setattr(main, "get_question", question)
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=50))
    sessions = AsyncMock(return_value=[{"id": "saved", "exam_id": "rrb_ntpc",
                                        "expires_at": now + timedelta(hours=1)}])
    monkeypatch.setattr(firestore_backend, "list_practice_sessions", sessions)
    response = TestClient(main.app).get("/v1/today?user_id=another", headers={"Authorization": "Bearer test"})
    assert response.status_code == 200
    body = response.json()
    assert body["goal"]["completed_questions"] == 1
    assert body["goal"]["streak_days"] >= 1
    assert body["revision"]["due_count"] == 1
    assert body["primary_action"]["session_id"] == "saved"
    assert body["metrics"]["total_attempts"] == 2
    attempts.assert_awaited_once_with(user_id="owner", limit=200)
    sessions.assert_awaited_once_with(user_id="owner", limit=20)
    assert response.headers["Cache-Control"] == "no-store"


def test_today_rejects_missing_auth_and_sanitizes_upstream_failure(monkeypatch):
    client = TestClient(main.app)
    assert client.get("/v1/today").status_code == 401
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(side_effect=RuntimeError("private upstream")))
    response = client.get("/v1/today", headers={"Authorization": "Bearer test"})
    assert response.status_code == 503
    assert "private upstream" not in response.text
