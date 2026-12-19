import random

import httpx
import pytest
from fastapi import HTTPException

from app.learning_analytics import choose_question_strategy, summarize_attempt_rows
from app.upstream_contracts import _upstream_list, _upstream_object, _validate_attempt_rows


@pytest.mark.parametrize("payload", [None, 42, [], "invalid"])
def test_upstream_object_rejects_non_objects(payload):
    with pytest.raises(HTTPException) as exc:
        _upstream_object(httpx.Response(200, json=payload), "Invalid upstream")
    assert exc.value.status_code == 502
    assert exc.value.detail == "Invalid upstream"


@pytest.mark.parametrize("payload", [None, {}, [None], [1], ["bad"], [{}, []]])
def test_upstream_list_rejects_bad_shapes(payload):
    with pytest.raises(HTTPException) as exc:
        _upstream_list(httpx.Response(200, json=payload), "Invalid upstream")
    assert exc.value.status_code == 502


@pytest.mark.parametrize("answer", [[], {}, None, 0, "E", ""])
def test_malformed_history_answer_is_bad_gateway_not_type_error(answer):
    row = {"question_id": "q", "is_correct": True, "elapsed_ms": 20,
           "answer_given": answer, "created_at": "2026-01-01",
           "questions": {"question_text": "Question", "source_document": "Source", "source_page": 1}}
    with pytest.raises(HTTPException) as exc:
        _validate_attempt_rows([row], require_history_details=True)
    assert exc.value.status_code == 502


def test_analytics_invariants_over_seeded_attempt_histories():
    rng = random.Random(922)
    for size in range(100):
        rows = [{"question_id": str(rng.randrange(10)), "is_correct": rng.choice([True, False]),
                 "elapsed_ms": rng.randrange(3600001),
                 "questions": {"topics": {"slug": str(rng.randrange(5)), "name": "Topic"}}}
                for _ in range(size)]
        summary = summarize_attempt_rows(rows)
        assert summary["total_attempts"] == size
        assert sum(t["attempts"] for t in summary["topic_performance"]) == size
        if size:
            assert 0 <= summary["overall_accuracy_pct"] <= 100
            assert 0 <= summary["last_5_accuracy_pct"] <= 100
        else:
            assert summary["overall_accuracy_pct"] is None
        weak = summary["weakest_topic"]
        if weak:
            assert weak["attempts"] >= 3


@pytest.mark.parametrize(("topic", "count", "expected"), [
    (None, 0, "baseline"), ({"slug": "math"}, 4, "mixed_baseline"),
    ({"slug": "math"}, 5, "weak_topic_focus"),
])
def test_question_selection_boundary(topic, count, expected):
    assert choose_question_strategy(topic, count, 5)[0] == expected
