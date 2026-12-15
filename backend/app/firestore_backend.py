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

