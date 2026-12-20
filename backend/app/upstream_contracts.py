"""Validate untrusted upstream database contracts before using them."""
import json

from fastapi import HTTPException


def _upstream_object(response, detail: str) -> dict:
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=detail) from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail=detail)
    return payload


def _upstream_list(response, detail: str) -> list[dict]:
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=detail) from exc
    if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
        raise HTTPException(status_code=502, detail=detail)
    return payload


def _validate_public_questions(rows: list[dict], exam_id: str) -> None:
    """Fail closed if the database returns HTTP 200 with malformed published questions."""
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise HTTPException(status_code=502, detail="Question database returned invalid records.")
    seen_ids: set[str] = set()
    for row in rows:
        question_id = row.get("id")
        if not isinstance(question_id, str) or not question_id.strip():
            raise HTTPException(status_code=502, detail="Question database returned a question without an ID.")
        if question_id in seen_ids:
            raise HTTPException(status_code=502, detail="Question database returned duplicate question IDs.")
        seen_ids.add(question_id)
        if row.get("exam_id") != exam_id:
            raise HTTPException(status_code=502, detail="Question database returned a question for the wrong exam.")
        if not isinstance(row.get("question_text"), str) or not row["question_text"].strip():
            raise HTTPException(status_code=502, detail="Question database returned empty question wording.")
        options = row.get("options")
        if (
            not isinstance(options, list)
            or len(options) != 4
            or any(not isinstance(option, str) or not option.strip() for option in options)
        ):
            raise HTTPException(status_code=502, detail="Question database returned invalid multiple-choice options.")
        if not isinstance(row.get("source_document"), str) or not row["source_document"].strip():
            raise HTTPException(status_code=502, detail="Question database returned missing source attribution.")
        if not isinstance(row.get("source_page"), (str, int)) or not str(row["source_page"]).strip():
            raise HTTPException(status_code=502, detail="Question database returned missing source-page attribution.")


def _validate_history_details(row: dict, question: dict | None) -> None:
    """Require the additional fields needed when returning attempt history."""
    if row.get("answer_given") not in ("A", "B", "C", "D"):
        raise HTTPException(status_code=502, detail="Attempt history returned an invalid submitted answer.")
    if not isinstance(row.get("created_at"), str) or not row["created_at"].strip():
        raise HTTPException(status_code=502, detail="Attempt history returned an invalid timestamp.")
    if not isinstance(question, dict):
        raise HTTPException(status_code=502, detail="Attempt history is missing question metadata.")
    if not isinstance(question.get("question_text"), str) or not question["question_text"].strip():
        raise HTTPException(status_code=502, detail="Attempt history returned empty question wording.")
    if not isinstance(question.get("source_document"), str) or not question["source_document"].strip():
        raise HTTPException(status_code=502, detail="Attempt history is missing source attribution.")
    if not isinstance(question.get("source_page"), (str, int)) or not str(question["source_page"]).strip():
        raise HTTPException(status_code=502, detail="Attempt history is missing source-page attribution.")


def _validate_attempt_rows(rows: list[dict], require_history_details: bool = False) -> None:
    """Validate database attempt rows before analytics/history code can misreport or crash."""
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise HTTPException(status_code=502, detail="Attempt database returned invalid records.")
    for row in rows:
        if not isinstance(row.get("question_id"), str) or not row["question_id"].strip():
            raise HTTPException(status_code=502, detail="Attempt database returned an attempt without a question ID.")
        if type(row.get("is_correct")) is not bool:
            raise HTTPException(status_code=502, detail="Attempt database returned an invalid correctness value.")
        elapsed = row.get("elapsed_ms")
        if type(elapsed) is not int or elapsed < 0:
            raise HTTPException(status_code=502, detail="Attempt database returned an invalid elapsed time.")
        question = row.get("questions")
        if question is not None and not isinstance(question, dict):
            raise HTTPException(status_code=502, detail="Attempt database returned invalid question metadata.")
        if isinstance(question, dict) and question.get("topics") is not None and not isinstance(question["topics"], dict):
            raise HTTPException(status_code=502, detail="Attempt database returned invalid topic metadata.")
        if require_history_details:
            _validate_history_details(row, question)
