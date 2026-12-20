"""Opt-in durable learner services; enable only after the cloud migrations pass."""
import os
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from app.firestore_backend import is_enabled as firestore_enabled
from app.identity import resolve_app_user_id
from app.resilience import safe_get

router = APIRouter(prefix="/v1", tags=["Learner services"])
bearer = HTTPBearer(auto_error=False)


@dataclass
class Learner:
    user_id: str
    base: str
    headers: dict
    client: httpx.AsyncClient
    firestore: bool = False


async def authenticated_learner(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if os.getenv("LEARNER_SERVICES_ENABLED", "false").lower() != "true":
        raise HTTPException(404, "Learner services are not enabled.")
    if credentials is None:
        raise HTTPException(401, "Bearer access token required.")
    firestore_mode = firestore_enabled()
    base = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon = os.getenv("SUPABASE_ANON_KEY", "")
    service = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not firestore_mode and not all((base, anon, service)):
        raise HTTPException(503, "Learner services are not configured.")
    from app.main import pooled_http_client

    try:
        async with pooled_http_client(12.0) as client:
            user_id = await resolve_app_user_id(client, credentials.credentials, base, anon, service)
            yield Learner(user_id, base, {"apikey": service, "Authorization": f"Bearer {service}"}, client, firestore_mode)
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Learner data service is temporarily unavailable.") from exc


async def rpc(ctx: Learner, name: str, payload: dict):
    response = await ctx.client.post(f"{ctx.base}/rest/v1/rpc/{name}", headers=ctx.headers,
                                     json={**payload, "p_user_id": ctx.user_id})
    if response.status_code >= 400:
        try:
            payload_error = response.json()
            code = payload_error.get("code") if isinstance(payload_error, dict) else None
            if not isinstance(code, str):
                code = None
        except (ValueError, AttributeError):
            code = None
        errors = {"PT403": (403, "Account access restricted."),
                  "P0002": (404, "Session or eligible verified questions not found."),
                  "23505": (409, "The idempotency key or question was already submitted."),
                  "23514": (409, "This practice session has ended."),
                  "22023": (422, "Invalid learner request.")}
        status, detail = errors.get(code, (503, "Learner data service is unavailable."))
        raise HTTPException(status, detail)
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(502, "Learner service returned an invalid response.") from exc


async def rows(ctx: Learner, table: str, params: dict) -> list:
    response = await safe_get(ctx.client, f"{ctx.base}/rest/v1/{table}",
                              params=params, headers=ctx.headers)
    response.raise_for_status()
    try:
        result = response.json()
    except ValueError as exc:
        raise HTTPException(502, "Learner service returned invalid records.") from exc
    if not isinstance(result, list) or any(not isinstance(row, dict) for row in result):
        raise HTTPException(502, "Learner service returned invalid records.")
    return result


class NewSession(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exam_id: Literal["rrb_ntpc"] = "rrb_ntpc"
    count: int = Field(default=10, ge=1, le=50)
    mode: Literal["practice", "revision"] = "practice"


class SessionAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: UUID
    answer_given: Literal["A", "B", "C", "D"]
    elapsed_ms: int = Field(ge=0, le=3600000)


@router.post("/practice-sessions", status_code=201)
async def create_session(payload: NewSession, idempotency_key: UUID = Header(alias="Idempotency-Key"),
                         ctx: Learner = Depends(authenticated_learner)):
    if ctx.firestore:
        from app.firestore_backend import create_practice_session
        try:
            return await create_practice_session(user_id=ctx.user_id, session_id=str(idempotency_key),
                                                 exam_id=payload.exam_id, count=payload.count, mode=payload.mode)
        except LookupError as exc:
            raise HTTPException(404, "Session or eligible verified questions not found.") from exc
        except PermissionError as exc:
            raise HTTPException(403, "Account access restricted.") from exc
        except ValueError as exc:
            raise HTTPException(422, "Invalid learner request.") from exc
    return await rpc(ctx, "create_practice_session", {
        "p_session_id": str(idempotency_key), "p_exam_id": payload.exam_id,
        "p_count": payload.count, "p_mode": payload.mode,
    })


@router.get("/practice-sessions")
async def list_sessions(ctx: Learner = Depends(authenticated_learner),
                        limit: int = Query(default=20, ge=1, le=50)):
    if ctx.firestore:
        from app.firestore_backend import list_practice_sessions
        return {"sessions": await list_practice_sessions(user_id=ctx.user_id, limit=limit)}
    return {"sessions": await rows(ctx, "practice_sessions", {
        "select": "id,exam_id,mode,created_at,expires_at,completed_at,question_ids",
        "user_id": f"eq.{ctx.user_id}", "order": "created_at.desc,id.desc", "limit": str(limit),
    })}


@router.get("/practice-sessions/{session_id}")
async def get_session(session_id: UUID, ctx: Learner = Depends(authenticated_learner)):
    if ctx.firestore:
        from app.firestore_backend import get_practice_session
        session = await get_practice_session(user_id=ctx.user_id, session_id=str(session_id))
        if not session:
            raise HTTPException(404, "Session not found.")
        fields = ("id", "exam_id", "mode", "question_ids", "created_at", "expires_at", "completed_at", "unavailable_question_count")
        from app.firestore_backend import public_session_question
        return {**{k: session[k] for k in fields if k in session},
                "questions": [public_session_question(q) for q in session.get("questions", [])],
                "answers": [{k: a[k] for k in ("id", "question_id", "answer_given", "is_correct", "elapsed_ms") if k in a}
                            for a in session.get("answers", [])]}
    sessions = await rows(ctx, "practice_sessions", {
        "select": "id,exam_id,mode,created_at,expires_at,completed_at,question_ids",
        "id": f"eq.{session_id}", "user_id": f"eq.{ctx.user_id}", "limit": "1",
    })
    if not sessions:
        raise HTTPException(404, "Session not found.")
    session = sessions[0]
    try:
        ids = [str(UUID(value)) for value in session["question_ids"]]
        if not 1 <= len(ids) <= 50:
            raise ValueError("Invalid session size")
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(502, "Session contains invalid question identifiers.") from exc
    questions = await rows(ctx, "questions", {
        "select": "id,exam_id,question_text,options,source_document,source_page",
        "id": "in.(" + ",".join(ids) + ")", "active": "eq.true", "source_verified": "eq.true",
    })
    # The explicit projection is a second boundary against future upstream changes.
    fields = ("id", "exam_id", "question_text", "options", "source_document", "source_page")
    by_id = {q["id"]: {k: q.get(k) for k in fields} for q in questions if q.get("id") in ids}
    # Do not return arbitrary session columns if the provider expands its projection.
    session = {k: session[k] for k in ("id", "exam_id", "mode", "created_at", "expires_at",
                                      "completed_at", "question_ids") if k in session}
    session["questions"] = [by_id[qid] for qid in ids if qid in by_id]
    session["unavailable_question_count"] = len(ids) - len(by_id)
    answers = await rows(ctx, "practice_session_answers", {
        "select": "question_id,attempts!inner(id,answer_given,is_correct,elapsed_ms,user_id)",
        "session_id": f"eq.{session_id}", "attempts.user_id": f"eq.{ctx.user_id}",
    })
    session["answers"] = [{"question_id": a["question_id"],
                           **{k: a["attempts"].get(k) for k in ("id", "answer_given", "is_correct", "elapsed_ms")}}
                          for a in answers]
    return session


@router.post("/practice-sessions/{session_id}/answers")
async def submit_answer(session_id: UUID, payload: SessionAnswer,
                        idempotency_key: UUID = Header(alias="Idempotency-Key"),
                        ctx: Learner = Depends(authenticated_learner)):
    if ctx.firestore:
        from app.firestore_backend import submit_practice_answer
        try:
            return await submit_practice_answer(user_id=ctx.user_id, session_id=str(session_id),
                                                question_id=str(payload.question_id), idempotency_key=str(idempotency_key),
                                                answer_given=payload.answer_given, elapsed_ms=payload.elapsed_ms)
        except LookupError as exc:
            raise HTTPException(404, "Session or eligible verified questions not found.") from exc
        except ValueError as exc:
            raise HTTPException(409, "Session ended or answer already submitted.") from exc
        except PermissionError as exc:
            raise HTTPException(403, "Account access restricted.") from exc
        except Exception as exc:
            raise HTTPException(503, "Learner data service is unavailable.") from exc
    return await rpc(ctx, "submit_practice_answer", {
        "p_session_id": str(session_id), "p_question_id": str(payload.question_id),
        "p_key": str(idempotency_key), "p_answer": payload.answer_given, "p_elapsed": payload.elapsed_ms,
    })


@router.get("/revision/due")
async def revision_due(ctx: Learner = Depends(authenticated_learner),
                       limit: int = Query(default=20, ge=1, le=50)):
    if ctx.firestore:
        from datetime import datetime, timezone

        from app.firestore_backend import due_question_ids, get_question, list_attempts
        attempts = await list_attempts(user_id=ctx.user_id, limit=1000)
        items = []
        for question_id in due_question_ids(attempts, datetime.now(timezone.utc)):
            question = await get_question(question_id)
            if question:
                items.append({"question_id": question_id, "question_text": question.get("question_text"),
                              "source_document": question.get("source_document"), "source_page": question.get("source_page")})
            if len(items) >= limit:
                break
        return {"items": items, "schedule": "Latest incorrect answers become due after 24 hours; a later correct answer removes them."}
    return {"items": await rpc(ctx, "due_revision", {"p_limit": limit}),
            "schedule": "Latest incorrect answers become due after 24 hours; a later correct answer removes them."}


@router.get("/me/export")
async def export_data(dataset: Literal["attempts", "practice_sessions"] = "attempts",
                      limit: int = Query(default=100, ge=1, le=500),
                      offset: int = Query(default=0, ge=0),
                      ctx: Learner = Depends(authenticated_learner)):
    if ctx.firestore:
        from app.firestore_backend import list_attempts, list_practice_sessions
        data = (await list_attempts(user_id=ctx.user_id, limit=limit, offset=offset)
                if dataset == "attempts" else await list_practice_sessions(user_id=ctx.user_id, limit=limit, offset=offset))
        fields = ("id", "question_id", "answer_given", "is_correct", "elapsed_ms", "confidence", "created_at", "session_id") if dataset == "attempts" else ("id", "exam_id", "mode", "question_ids", "created_at", "expires_at", "completed_at")
        return {"learner_id": ctx.user_id, "dataset": dataset, "records": [{key: row.get(key) for key in fields} for row in data],
                "next_offset": offset + limit if len(data) == limit else None}
    fields = ("id,question_id,answer_given,is_correct,elapsed_ms,confidence,created_at" if dataset == "attempts"
              else "id,exam_id,mode,question_ids,created_at,expires_at,completed_at")
    data = await rows(ctx, dataset, {"select": fields, "user_id": f"eq.{ctx.user_id}",
                                   "order": "created_at.asc,id.asc", "limit": str(limit + 1),
                                   "offset": str(offset)})
    return {"learner_id": ctx.user_id, "dataset": dataset,
            "records": [{key: row.get(key) for key in fields.split(",")} for row in data[:limit]],
            "next_offset": offset + limit if len(data) > limit else None}
