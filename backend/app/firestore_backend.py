"""Firestore data boundary for the Firebase-only backend migration.

This module deliberately contains no fallback to Supabase. Callers must opt in
with DATA_BACKEND=firestore; missing Firebase configuration fails closed. The
repository methods are asynchronous wrappers around the Admin SDK's synchronous
client and keep provider access out of route handlers.
"""
from __future__ import annotations

import asyncio
import os
from typing import Any

from firebase_admin import firestore

from app.firebase_auth import FirebaseAuthConfigurationError, get_firebase_app


class FirestoreConfigurationError(RuntimeError):
    """Firestore is not configured for this process."""


def is_enabled() -> bool:
    return os.getenv("DATA_BACKEND", "supabase").strip().lower() == "firestore"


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


async def ensure_user(uid: str, *, provider: str = "firebase") -> dict[str, Any]:
    """Create or return the stable Firestore learner document idempotently."""
    client = get_firestore_client()

    def operation():
        ref = _user_ref(client, uid)
        snapshot = ref.get()
        if snapshot.exists:
            data = snapshot.to_dict() or {}
            if data.get("provider") not in (None, provider):
                raise PermissionError("Firebase identity belongs to another provider")
            return {"id": ref.id, **data}
        data = {"provider": provider, "access_state": "active", "access_version": 0}
        ref.set(data)
        return {"id": ref.id, **data}

    return await asyncio.to_thread(operation)


async def get_published_questions(*, exam_id: str, limit: int, offset: int = 0) -> list[dict[str, Any]]:
    """Read only source-verified active questions from Firestore."""
    if exam_id != "rrb_ntpc":
        raise ValueError("Unsupported exam")
    if not 1 <= limit <= 50 or offset < 0:
        raise ValueError("Invalid question page")
    client = get_firestore_client()

    def operation():
        query = (client.collection("questions")
                 .where("exam_id", "==", exam_id)
                 .where("active", "==", True)
                 .where("source_verified", "==", True)
                 .order_by("id"))
        documents = list(query.stream())
        return [{"id": doc.id, **(doc.to_dict() or {})} for doc in documents[offset:offset + limit]]

    return await asyncio.to_thread(operation)


async def count_published_questions(*, exam_id: str) -> int:
    if exam_id != "rrb_ntpc":
        raise ValueError("Unsupported exam")
    client = get_firestore_client()

    def operation():
        query = (client.collection("questions")
                 .where("exam_id", "==", exam_id)
                 .where("active", "==", True)
                 .where("source_verified", "==", True))
        return sum(1 for _ in query.stream())

    return await asyncio.to_thread(operation)


async def get_question(question_id: str) -> dict[str, Any] | None:
    client = get_firestore_client()

    def operation():
        snapshot = client.collection("questions").document(question_id).get()
        if not snapshot.exists:
            return None
        value = snapshot.to_dict() or {}
        if value.get("active") is not True or value.get("source_verified") is not True:
            return None
        return {"id": snapshot.id, **value}

    return await asyncio.to_thread(operation)


async def save_attempt(*, user_id: str, question_id: str, idempotency_key: str,
                       answer_given: str, is_correct: bool, elapsed_ms: int,
                       confidence: int | None) -> tuple[dict[str, Any], bool]:
    """Create an attempt once; return (record, created)."""
    client = get_firestore_client()

    def operation():
        ref = client.collection("users").document(user_id).collection("attempts").document(idempotency_key)
        transaction = client.transaction()

        @firestore.transactional
        def write(tx):
            snapshot = ref.get(transaction=tx)
            if snapshot.exists:
                existing = snapshot.to_dict() or {}
                if any(existing.get(key) != value for key, value in {
                    "question_id": question_id, "answer_given": answer_given,
                    "elapsed_ms": elapsed_ms, "confidence": confidence,
                }.items()):
                    raise ValueError("Idempotency-Key was already used for a different answer.")
                return {"id": ref.id, **existing}, False
            record = {"question_id": question_id, "answer_given": answer_given,
                      "is_correct": is_correct, "elapsed_ms": elapsed_ms,
                      "confidence": confidence, "user_id": user_id,
                      "created_at": firestore.SERVER_TIMESTAMP}
            tx.set(ref, record)
            return {"id": ref.id, **record}, True

        return write(transaction)

    return await asyncio.to_thread(operation)


async def list_attempts(*, user_id: str, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    client = get_firestore_client()

    def operation():
        docs = list(client.collection("users").document(user_id).collection("attempts")
                   .order_by("created_at", direction=firestore.Query.DESCENDING).stream())
        return [{"id": doc.id, **(doc.to_dict() or {})} for doc in docs[offset:offset + limit]]

    return await asyncio.to_thread(operation)


async def create_lifecycle_request(*, user_id: str, request_id: str, action: str) -> dict[str, str]:
    """Create an idempotent deletion/recovery request under the owning user."""
    if action not in {"deletion", "recovery"}:
        raise ValueError("Unsupported lifecycle action")
    client = get_firestore_client()

    def operation():
        ref = (client.collection("users").document(user_id)
               .collection(f"{action}_requests").document(request_id))
        snapshot = ref.get()
        if snapshot.exists:
            data = snapshot.to_dict() or {}
            return {"request_id": ref.id, "status": data.get("status", "pending")}
        status = "review" if action == "recovery" else "pending"
        ref.set({"status": status, "created_at": firestore.SERVER_TIMESTAMP})
        return {"request_id": ref.id, "status": status}

    return await asyncio.to_thread(operation)

