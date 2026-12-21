"""Transactional, server-only receipt journal. Not a purchase or access endpoint.

No raw purchase token or entitlement authorization is stored here. A separate
fulfillment and revocation service must be enabled before any paid access.
"""
from __future__ import annotations

import asyncio
import re
import secrets
import time
from datetime import datetime

from firebase_admin import firestore
from google.api_core.exceptions import Aborted

from app.firestore_backend import enforce_active_access
from app.play_billing import PRODUCT_PATTERN, VerifiedSubscription

FINGERPRINT = re.compile(r"[a-f0-9]{64}")


class ReceiptConflict(ValueError):
    """An existing receipt cannot be transferred or overwritten."""


def _commit_with_contention_retry(db, transactional):
    """Retry only confirmed-aborted transactions with a fresh transaction.

    The SDK already retries internally; exhausted SDK retries wrap Aborted in
    ValueError. Never retry ambiguous commits, validation errors or conflicts.
    """
    for attempt in range(3):
        try:
            return transactional(db.transaction())
        except (Aborted, ValueError) as exc:
            if not isinstance(exc, Aborted) and not isinstance(exc.__cause__, Aborted):
                raise
            if attempt == 2:
                raise
            time.sleep((2 ** attempt) * 0.1 + secrets.randbelow(100) / 1000)
    raise AssertionError("Unreachable transaction retry state")


async def record_verified_receipt(db, *, uid: str, receipt: VerifiedSubscription,
                                  observed_at: datetime) -> dict:
    """Atomically bind a verified receipt to one active account.

    Older observations cannot overwrite newer ones. Conflicting observations
    at the same instant fail closed. No access flag is ever written.
    """
    if (not isinstance(uid, str) or not uid or "/" in uid
            or not FINGERPRINT.fullmatch(receipt.token_fingerprint)
            or not PRODUCT_PATTERN.fullmatch(receipt.product_id)
            or observed_at.tzinfo is None or receipt.expires_at.tzinfo is None
            or receipt.expires_at <= observed_at
            or type(receipt.acknowledged) is not bool):
        raise ValueError("Invalid receipt journal inputs")

    def operation():
        user_ref = db.collection("users").document(uid)
        receipt_ref = db.collection("billing_receipts").document(receipt.token_fingerprint)

        @firestore.transactional
        def record(tx):
            user = user_ref.get(transaction=tx)
            existing = receipt_ref.get(transaction=tx)
            enforce_active_access((user.to_dict() or {}) if user.exists else {})
            proposed = {"owner": uid, "product_id": receipt.product_id,
                        "expires_at": receipt.expires_at,
                        "acknowledged": receipt.acknowledged, "observed_at": observed_at}
            if existing.exists:
                prior = existing.to_dict() or {}
                # Terminal revocation can arrive before the first observation.
                if prior.get("revoked") is True:
                    raise ReceiptConflict("Receipt is revoked")
                if prior.get("owner") != uid or prior.get("product_id") != receipt.product_id:
                    raise ReceiptConflict("Receipt is already bound")
                previous_at = prior.get("observed_at")
                if not isinstance(previous_at, datetime) or previous_at.tzinfo is None:
                    raise ReceiptConflict("Receipt journal is invalid")
                if previous_at > observed_at:
                    return {"status": "stale"}
                if previous_at == observed_at:
                    if any(prior.get(k) != v for k, v in proposed.items()):
                        raise ReceiptConflict("Receipt observation conflicts")
                    return {"status": "unchanged"}
                if prior.get("acknowledged") is True and not receipt.acknowledged:
                    raise ReceiptConflict("Acknowledgment cannot regress")
            tx.set(receipt_ref, {**proposed, "revoked": False})
            return {"status": "recorded"}

        return _commit_with_contention_retry(db, record)
    return await asyncio.to_thread(operation)


async def revoke_recorded_receipt(db, *, fingerprint: str) -> bool:
    """Persist a trusted, confirmed terminal revocation; no client caller.

    Even if the receipt has never been observed, retain a minimal terminal
    marker so an out-of-order or concurrent observation cannot bind it later.
    This is not for temporary billing holds or unverified event notifications.
    A successful durable mark (including an earlier mark) returns True.
    """
    if not isinstance(fingerprint, str) or not FINGERPRINT.fullmatch(fingerprint):
        raise ValueError("Invalid receipt fingerprint")

    def operation():
        ref = db.collection("billing_receipts").document(fingerprint)

        @firestore.transactional
        def revoke(tx):
            snapshot = ref.get(transaction=tx)
            if not snapshot.exists:
                tx.set(ref, {"revoked": True, "revoked_at": firestore.SERVER_TIMESTAMP})
            elif (snapshot.to_dict() or {}).get("revoked") is not True:
                tx.update(ref, {"revoked": True, "revoked_at": firestore.SERVER_TIMESTAMP})
            return True
        return _commit_with_contention_retry(db, revoke)
    return await asyncio.to_thread(operation)
