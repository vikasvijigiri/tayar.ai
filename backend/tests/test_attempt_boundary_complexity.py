"""Regression tests for analytics versus history trust boundaries."""
import pytest
from fastapi import HTTPException

from app.upstream_contracts import _validate_attempt_rows


def valid_attempt():
    return {
        "question_id": "q1",
        "is_correct": False,
        "elapsed_ms": 0,
        "answer_given": "D",
        "created_at": "2026-12-20T00:00:00Z",
        "questions": {
            "question_text": "Question",
            "source_document": "Published source",
            "source_page": 0,
            "topics": {"slug": "math"},
        },
    }


@pytest.mark.parametrize(("field", "value", "detail"), [
    ("question_id", " ", "Attempt database returned an attempt without a question ID."),
    ("is_correct", 1, "Attempt database returned an invalid correctness value."),
    ("elapsed_ms", True, "Attempt database returned an invalid elapsed time."),
    ("elapsed_ms", -1, "Attempt database returned an invalid elapsed time."),
    ("questions", [], "Attempt database returned invalid question metadata."),
    ("questions", {"topics": []}, "Attempt database returned invalid topic metadata."),
    ("answer_given", [], "Attempt history returned an invalid submitted answer."),
    ("created_at", " ", "Attempt history returned an invalid timestamp."),
    ("questions", None, "Attempt history is missing question metadata."),
    ("questions", {}, "Attempt history returned empty question wording."),
    ("questions", {"question_text": "Q"}, "Attempt history is missing source attribution."),
    ("questions", {"question_text": "Q", "source_document": "S"}, "Attempt history is missing source-page attribution."),
])
def test_invalid_history_remains_a_specific_bad_gateway(field, value, detail):
    with pytest.raises(HTTPException) as exc:
        _validate_attempt_rows([{**valid_attempt(), field: value}], require_history_details=True)
    assert exc.value.status_code == 502
    assert exc.value.detail == detail


def test_history_fields_are_not_required_for_analytics():
    _validate_attempt_rows([{
        "question_id": "q1", "is_correct": False, "elapsed_ms": 0, "questions": None,
    }])


def test_empty_and_valid_attempt_history():
    _validate_attempt_rows([], require_history_details=True)
    _validate_attempt_rows([valid_attempt(), valid_attempt()], require_history_details=True)


def test_database_validation_precedes_history_validation():
    row = {**valid_attempt(), "is_correct": 1, "answer_given": "E"}
    with pytest.raises(HTTPException) as exc:
        _validate_attempt_rows([row], require_history_details=True)
    assert exc.value.detail == "Attempt database returned an invalid correctness value."
