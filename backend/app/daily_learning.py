"""Learner-local calendar summaries derived from bounded verified attempt history."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

LEARNER_ZONE = ZoneInfo("Asia/Kolkata")


def daily_learning_goal(rows: list[dict], now: datetime, target: int = 10) -> dict:
    if now.tzinfo is None or target < 1:
        raise ValueError("A timezone-aware clock and positive target are required")
    today = now.astimezone(LEARNER_ZONE).date()
    dates = set()
    completed = 0
    for row in rows:
        timestamp = row.get("created_at")
        if not isinstance(timestamp, datetime):
            continue
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        if timestamp > now:
            continue
        day = timestamp.astimezone(LEARNER_ZONE).date()
        dates.add(day)
        if day == today:
            completed += 1
    # A streak remains current through yesterday until today's practice ends.
    cursor = today if today in dates else today - timedelta(days=1)
    streak = 0
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    completed = min(completed, target)
    return {"target_questions": target, "completed_questions": completed,
            "progress_pct": round(completed * 100 / target),
            "streak_days": streak, "timezone": "Asia/Kolkata"}


def daily_revision(rows: list[dict], now: datetime, enabled: bool) -> dict:
    """Latest verified incorrect attempts aged 24h, from newest-first history."""
    result = {"due_count": 0, "oldest_due_at": None, "available": enabled}
    if not enabled:
        return result
    seen = set()
    due = []
    for row in rows:
        qid = row.get("question_id")
        if not isinstance(qid, str) or not qid or qid in seen:
            continue
        seen.add(qid)
        timestamp = row.get("created_at")
        if (row.get("is_correct") is False and isinstance(timestamp, datetime)
                and timestamp.tzinfo is not None and timestamp <= now - timedelta(days=1)):
            due.append(timestamp + timedelta(days=1))
    return {"due_count": len(due),
            "oldest_due_at": min(due).isoformat() if due else None, "available": True}
