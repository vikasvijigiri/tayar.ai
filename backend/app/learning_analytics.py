"""Pure learner analytics and question-selection policy; no I/O."""


def choose_question_strategy(weakest_topic: dict | None, topic_question_count: int, limit: int) -> tuple[str, str]:
    if not weakest_topic:
        return "baseline", "baseline_not_established"
    if topic_question_count >= limit:
        return "weak_topic_focus", "sufficient_verified_topic_coverage"
    return "mixed_baseline", "insufficient_verified_questions_for_full_set"


def summarize_attempt_rows(rows: list[dict]) -> dict:
    total = len(rows)
    correct = sum(1 for row in rows if row.get("is_correct") is True)
    last_five = rows[:5]
    last_five_correct = sum(1 for row in last_five if row.get("is_correct") is True)
    average_elapsed_ms = round(sum(int(row.get("elapsed_ms") or 0) for row in rows) / total) if total else None

    topic_stats = {}
    seen_questions = set()
    repeat_rows = []
    for row in rows:
        question_id = row.get("question_id")
        if question_id:
            if question_id in seen_questions:
                repeat_rows.append(row)
            else:
                seen_questions.add(question_id)
        question = row.get("questions") or {}
        topic = question.get("topics") or {}
        topic_slug = topic.get("slug") or str(question.get("topic_id") or "unclassified")
        topic_name = topic.get("name") or ("Unclassified" if topic_slug == "unclassified" else topic_slug)
        stats = topic_stats.setdefault(topic_slug, {"topic": topic_name, "attempts": 0, "correct": 0, "elapsed_ms": 0})
        stats["attempts"] += 1
        stats["correct"] += 1 if row.get("is_correct") is True else 0
        stats["elapsed_ms"] += int(row.get("elapsed_ms") or 0)

    topic_performance = []
    for slug, stats in topic_stats.items():
        topic_performance.append({
            "slug": slug,
            "topic": stats["topic"],
            "attempts": stats["attempts"],
            "accuracy_pct": round(stats["correct"] * 100 / stats["attempts"], 1),
            "average_time_seconds": round(stats["elapsed_ms"] / stats["attempts"] / 1000, 1),
        })
    topic_performance.sort(key=lambda item: (item["accuracy_pct"], -item["attempts"]))
    eligible_weak_topics = [topic for topic in topic_performance if topic["attempts"] >= 3]
    repeat_correct = sum(1 for row in repeat_rows if row.get("is_correct") is True)

    return {
        "total_attempts": total,
        "overall_accuracy_pct": round(correct * 100 / total, 1) if total else None,
        "last_5_accuracy_pct": round(last_five_correct * 100 / len(last_five), 1) if last_five else None,
        "average_time_seconds": round(average_elapsed_ms / 1000, 1) if average_elapsed_ms is not None else None,
        "repeat_accuracy_pct": round(repeat_correct * 100 / len(repeat_rows), 1) if repeat_rows else None,
        "recent_attempts": len(last_five),
        "weakest_topic": eligible_weak_topics[0] if eligible_weak_topics else None,
        "topic_performance": topic_performance,
        "data_window": "latest 1000 attempts",
    }
