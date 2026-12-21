"""Firestore data boundary for the Firebase-only backend migration.

This module deliberately contains no fallback to Supabase. Callers must opt in
with DATA_BACKEND=firestore; missing Firebase configuration fails closed. The
repository methods are asynchronous wrappers around the Admin SDK's synchronous
client and keep provider access out of route handlers.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from firebase_admin import firestore

from app.content_cache import QUESTION_CACHE, QUESTION_COUNT_CACHE, QUESTION_PAGE_CACHE
from app.firebase_auth import FirebaseAuthConfigurationError, get_firebase_app


class FirestoreConfigurationError(RuntimeError):
    """Firestore is not configured for this process."""


def is_enabled() -> bool:
    # Firebase/Firestore is the sole supported runtime backend. The old
    # Supabase adapter is retained only for historical tests and migrations.
    return True


def get_firestore_client():
    if not is_enabled():
        raise FirestoreConfigurationError("DATA_BACKEND must be set to firestore.")
    try:
        return firestore.client(app=get_firebase_app())
    except (FirebaseAuthConfigurationError, Exception) as exc:
        raise FirestoreConfigurationError(
            "Firebase Firestore is not configured."
        ) from exc


def _user_ref(client, uid: str):
    if not isinstance(uid, str) or not uid.strip():
        raise ValueError("Firebase UID is required")
    return client.collection("users").document(uid)


def enforce_active_access(data: dict[str, Any]) -> None:
    """Reject learner identities that are not explicitly active.

    Firebase token validity alone is not an application authorization decision.
    Missing or unknown access state fails closed so suspended, recovery, pending
    deletion, and deleted learners cannot regain access by signing in again.
    """
    if not isinstance(data, dict) or data.get("access_state") != "active":
        raise PermissionError("Account access restricted")


def lifecycle_transition(action: str, user_data: dict[str, Any]) -> tuple[str, str, int]:
    """Return the receipt status, locked account state and next version.

    Kept pure so lifecycle state changes can be regression-tested without a
    live Firestore project.
    """
    if action not in {"deletion", "recovery"}:
        raise ValueError("Unsupported lifecycle action")
    enforce_active_access(user_data)
    version = user_data.get("access_version", 0)
    if type(version) is not int or version < 0:
        raise ValueError("Invalid account access version")
    return (
        "review" if action == "recovery" else "pending",
        "recovery_review" if action == "recovery" else "deletion_pending",
        version + 1,
    )


async def ensure_user(uid: str, *, provider: str = "firebase") -> dict[str, Any]:
    """Create or return the stable Firestore learner document idempotently."""
    client = get_firestore_client()

    def operation():
        ref = _user_ref(client, uid)
        transaction = client.transaction()

        @firestore.transactional
        def onboard(tx):
            # A stale first-login read must not overwrite an identity created
            # and then locked by a concurrent lifecycle request. Firestore
            # retries the transaction if this document changes before commit.
            snapshot = ref.get(transaction=tx)
            if snapshot.exists:
                data = snapshot.to_dict() or {}
                if data.get("provider") not in (None, provider):
                    raise PermissionError("Firebase identity belongs to another provider")
                enforce_active_access(data)
                return {**data, "id": ref.id}
            data = {"provider": provider, "access_state": "active", "access_version": 0}
            tx.set(ref, data)
            return {"id": ref.id, **data}

        return onboard(transaction)

    return await asyncio.to_thread(operation)


async def get_published_questions(*, exam_id: str, limit: int, offset: int = 0, topic_id: str | None = None) -> list[dict[str, Any]]:
    """Read only source-verified active questions from Firestore."""
    if exam_id != "rrb_ntpc":
        raise ValueError("Unsupported exam")
    if not 1 <= limit <= 50 or offset < 0:
        raise ValueError("Invalid question page")
    cache_key = f"published:v2:{exam_id}:{limit}:{offset}:{topic_id}"
    cached = QUESTION_PAGE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    client = get_firestore_client()

    def operation():
        # Keep the read index-free. The verified bank is intentionally small,
        # and combining several filters with order_by requires a production
        # composite index that is easy to omit during a zero-cost migration.
        rows = []
        for document in client.collection("questions").stream():
            data = document.to_dict() or {}
            if (
                data.get("exam_id") == exam_id
                and (topic_id is None or data.get("topic_id") == topic_id)
                and data.get("active") is True
                and data.get("source_verified") is True
            ):
                rows.append({"id": document.id, **data})
        rows.sort(key=lambda row: str(row.get("id", "")))
        return rows[offset:offset + limit]

    rows = await asyncio.to_thread(operation)
    QUESTION_PAGE_CACHE.put(cache_key, rows)
    return rows


async def count_published_questions(*, exam_id: str, topic_id: str | None = None) -> int:
    if exam_id != "rrb_ntpc":
        raise ValueError("Unsupported exam")
    cache_key = f"published-count:v2:{exam_id}:{topic_id}"
    cached = QUESTION_COUNT_CACHE.get(cache_key)
    if cached is not None:
        return cached
    client = get_firestore_client()

    def operation():
        return sum(
            1
            for document in client.collection("questions").stream()
            if (data := (document.to_dict() or {})).get("exam_id") == exam_id
            and (topic_id is None or data.get("topic_id") == topic_id)
            and data.get("active") is True
            and data.get("source_verified") is True
        )

    count = await asyncio.to_thread(operation)
    QUESTION_COUNT_CACHE.put(cache_key, count)
    return count


async def get_question(question_id: str) -> dict[str, Any] | None:
    cache_key = f"question:v1:{question_id}"
    cached = QUESTION_CACHE.get(cache_key)
    if cached is not None:
        return cached
    client = get_firestore_client()

    def operation():
        snapshot = client.collection("questions").document(question_id).get()
        if not snapshot.exists:
            return None
        value = snapshot.to_dict() or {}
        if value.get("active") is not True or value.get("source_verified") is not True:
            return None
        return {"id": snapshot.id, **value}

    question = await asyncio.to_thread(operation)
    if question is not None:
        QUESTION_CACHE.put(cache_key, question)
    return question


async def save_attempt(*, user_id: str, question_id: str, idempotency_key: str,
                       answer_given: str, is_correct: bool, elapsed_ms: int,
                       confidence: int | None, session_id: str | None = None) -> tuple[dict[str, Any], bool]:
    """Create an attempt once; return (record, created)."""
    client = get_firestore_client()

    def operation():
        ref = client.collection("users").document(user_id).collection("attempts").document(idempotency_key)
        transaction = client.transaction()

        @firestore.transactional
        def write(tx):
            user_ref = _user_ref(client, user_id)
            user = user_ref.get(transaction=tx)
            enforce_active_access(user.to_dict() or {})
            snapshot = ref.get(transaction=tx)
            if snapshot.exists:
                existing = snapshot.to_dict() or {}
                if any(existing.get(key) != value for key, value in {
                    "question_id": question_id, "answer_given": answer_given,
                    "elapsed_ms": elapsed_ms, "confidence": confidence,
                    "session_id": session_id,
                }.items()):
                    raise ValueError("Idempotency-Key was already used for a different answer.")
                return {"id": ref.id, **existing}, False
            if session_id is not None:
                session_ref = user_ref.collection("practice_sessions").document(session_id)
                session_snapshot = session_ref.get(transaction=tx)
                session = session_snapshot.to_dict() or {}
                if not session_snapshot.exists or question_id not in session.get("question_ids", []):
                    raise LookupError("Session or question not found")
                expires = session.get("expires_at")
                if not isinstance(expires, datetime) or expires.tzinfo is None or expires <= datetime.now(timezone.utc) or session.get("completed_at"):
                    raise ValueError("This practice session has ended.")
                answered = list(session.get("answered_question_ids", []))
                if question_id in answered:
                    raise ValueError("Question was already answered.")
                answered.append(question_id)
                updates = {"answered_question_ids": answered}
                if len(answered) == len(session["question_ids"]):
                    updates["completed_at"] = firestore.SERVER_TIMESTAMP
                tx.update(session_ref, updates)
            record = {"question_id": question_id, "answer_given": answer_given,
                      "is_correct": is_correct, "elapsed_ms": elapsed_ms,
                      "confidence": confidence, "user_id": user_id,
                      # Keep practice answers bound to their session. This is
                      # required to prevent a resumed session from displaying
                      # unrelated attempts by the same learner.
                      "session_id": session_id,
                      "created_at": firestore.SERVER_TIMESTAMP}
            tx.set(ref, record)
            return {"id": ref.id, **record}, True

        return write(transaction)

    return await asyncio.to_thread(operation)


async def list_attempts(*, user_id: str, limit: int = 100, offset: int = 0,
                        session_id: str | None = None) -> list[dict[str, Any]]:
    client = get_firestore_client()

    def operation():
        query = client.collection("users").document(user_id).collection("attempts").order_by("created_at", direction=firestore.Query.DESCENDING)
        if session_id is None:
            query = query.offset(offset).limit(limit)
        docs = list(query.stream())
        rows = [{"id": doc.id, **(doc.to_dict() or {})} for doc in docs]
        if session_id is not None:
            rows = [row for row in rows if row.get("session_id") == session_id]
        return rows[offset:offset + limit] if session_id is not None else rows

    return await asyncio.to_thread(operation)


async def create_lifecycle_request(*, user_id: str, request_id: str, action: str) -> dict[str, str]:
    """Create an idempotent lifecycle request and lock the account state.

    The request receipt and access-state transition are one Firestore
    transaction. This prevents a deletion/recovery request from being visible
    without the corresponding authorization boundary, and makes retries safe.
    """
    if action not in {"deletion", "recovery"}:
        raise ValueError("Unsupported lifecycle action")
    client = get_firestore_client()

    def operation():
        user_ref = _user_ref(client, user_id)
        ref = user_ref.collection(f"{action}_requests").document(request_id)
        transaction = client.transaction()

        @firestore.transactional
        def write(tx):
            # Firestore transactions require all reads before writes.
            user_snapshot = user_ref.get(transaction=tx)
            snapshot = ref.get(transaction=tx)
            if snapshot.exists:
                data = snapshot.to_dict() or {}
                return {"request_id": ref.id, "status": data.get("status", "pending")}
            user_data = user_snapshot.to_dict() if user_snapshot.exists else None
            enforce_active_access(user_data or {})
            status, next_state, next_version = lifecycle_transition(action, user_data)
            tx.set(ref, {"status": status, "created_at": firestore.SERVER_TIMESTAMP,
                         "access_version": next_version})
            tx.update(user_ref, {"access_state": next_state,
                                 "access_version": next_version})
            return {"request_id": ref.id, "status": status}

        return write(transaction)

    return await asyncio.to_thread(operation)


PUBLIC_SESSION_QUESTION_FIELDS = ("id", "exam_id", "question_text", "options", "source_document", "source_page")


def public_session_question(question: dict[str, Any]) -> dict[str, Any]:
    return {key: question[key] for key in PUBLIC_SESSION_QUESTION_FIELDS if key in question}


def due_question_ids(attempts: list[dict[str, Any]], now: datetime) -> list[str]:
    """Attempts arrive newest first; only latest incorrect attempts aged 24h qualify."""
    seen = set()
    due = []
    for attempt in attempts:
        question_id = attempt.get("question_id")
        if not isinstance(question_id, str) or question_id in seen:
            continue
        seen.add(question_id)
        timestamp = attempt.get("created_at")
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None:
            continue
        if attempt.get("is_correct") is False and timestamp <= now - timedelta(days=1):
            due.append(question_id)
    return due


async def create_practice_session(*, user_id: str, session_id: str, exam_id: str,
                                  count: int, mode: str) -> dict[str, Any]:
    if exam_id != "rrb_ntpc" or mode not in {"practice", "revision"} or not 1 <= count <= 50:
        raise ValueError("Invalid practice session")
    client = get_firestore_client()
    user_ref = _user_ref(client, user_id)
    ref = user_ref.collection("practice_sessions").document(session_id)

    def existing():
        snapshot = ref.get()
        return snapshot.to_dict() if snapshot.exists else None

    previous = await asyncio.to_thread(existing)
    if previous is not None:
        if previous.get("exam_id") != exam_id or previous.get("mode") != mode or previous.get("requested_count") != count:
            raise ValueError("Session key already used for another request")
        return {"id": session_id, **previous}
    if mode == "revision":
        attempts = await list_attempts(user_id=user_id, limit=1000)
        questions = []
        for qid in due_question_ids(attempts, datetime.now(timezone.utc)):
            question = await get_question(qid)
            if question and question.get("exam_id") == exam_id:
                questions.append(question)
            if len(questions) >= count:
                break
    else:
        questions = await get_published_questions(exam_id=exam_id, limit=count)
    if not questions:
        raise LookupError("No eligible verified questions")

    def operation():
        transaction = client.transaction()

        @firestore.transactional
        def write(tx):
            user = user_ref.get(transaction=tx)
            snapshot = ref.get(transaction=tx)
            enforce_active_access(user.to_dict() or {})
            if snapshot.exists:
                data = snapshot.to_dict() or {}
                if data.get("exam_id") != exam_id or data.get("mode") != mode or data.get("requested_count") != count:
                    raise ValueError("Session key already used for another request")
                return {"id": ref.id, **data}
            now = datetime.now(timezone.utc)
            data = {"exam_id": exam_id, "mode": mode, "requested_count": count,
                    "question_ids": [q["id"] for q in questions], "created_at": now,
                    "expires_at": now + timedelta(minutes=8), "completed_at": None}
            tx.set(ref, data)
            return {"id": ref.id, **data}

        return write(transaction)

    return await asyncio.to_thread(operation)


async def list_practice_sessions(*, user_id: str, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
    client = get_firestore_client()
    def operation():
        docs = list(client.collection("users").document(user_id).collection("practice_sessions")
                   .order_by("created_at", direction=firestore.Query.DESCENDING).offset(offset).limit(limit).stream())
        return [{"id": d.id, **(d.to_dict() or {})} for d in docs]
    return await asyncio.to_thread(operation)


async def get_practice_session(*, user_id: str, session_id: str) -> dict[str, Any] | None:
    client = get_firestore_client()
    def operation():
        snap = client.collection("users").document(user_id).collection("practice_sessions").document(session_id).get()
        return ({"id": snap.id, **(snap.to_dict() or {})} if snap.exists else None)
    session = await asyncio.to_thread(operation)
    if not session:
        return None
    if not session.get("expires_at") and isinstance(session.get("created_at"), datetime):
        # Historical sessions may be viewed but cannot accept new answers.
        session["expires_at"] = session["created_at"]
    session["questions"] = [public_session_question(q) for qid in session.get("question_ids", [])
                            for q in [await get_question(str(qid))] if q]
    session["unavailable_question_count"] = len(session.get("question_ids", [])) - len(session["questions"])
    session["answers"] = await list_attempts(user_id=user_id, limit=1000, session_id=session_id)
    return session


async def submit_practice_answer(*, user_id: str, session_id: str, question_id: str,
                                 idempotency_key: str, answer_given: str, elapsed_ms: int) -> dict[str, Any]:
    session = await get_practice_session(user_id=user_id, session_id=session_id)
    if not session or question_id not in [str(x) for x in session.get("question_ids", [])]:
        raise LookupError("Session or question not found")
    question = await get_question(question_id)
    if not question or question.get("answer_key") not in {"A", "B", "C", "D"}:
        raise LookupError("Verified question not found")
    record, _ = await save_attempt(user_id=user_id, question_id=question_id,
                                   idempotency_key=idempotency_key, answer_given=answer_given,
                                   is_correct=answer_given == question["answer_key"], elapsed_ms=elapsed_ms,
                                   confidence=None, session_id=session_id)
    return {"id": record["id"], "question_id": question_id, "is_correct": record["is_correct"], "saved": True}

