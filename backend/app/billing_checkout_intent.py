"""Sandbox-only checkout reservation ledger; not a provider call or API route.

An authenticated server may reserve a test checkout intent in an isolated
Firestore database after an explicit sandbox enablement. A reservation is
never an order, a provider request, a payment or an entitlement.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime

from firebase_admin import firestore

from app.billing_catalog import ALLOWED_SUBSCRIPTIONS
from app.billing_ledger import _commit_with_contention_retry
from app.firestore_backend import enforce_active_access

_IDEMPOTENCY_KEY = re.compile(r"[A-Za-z0-9_-]{16,128}")
_CHANNEL_PROVIDER = {"play": "google_play", "direct_apk": "razorpay", "web": "razorpay"}


class CheckoutDisabled(RuntimeError):
    """Sandbox checkout reservation is not explicitly enabled."""


class CheckoutConflict(ValueError):
    """A previously consumed key cannot be reused with conflicting inputs."""


async def reserve_sandbox_checkout_intent(
    db,
    *,
    uid: str,
    idempotency_key: str,
    channel: str,
    product_id: str,
    sandbox_enabled: bool = False,
) -> dict:
    """Bind one stable test reservation to a current active Firebase identity.

    `sandbox_enabled` must be a server-owned configuration decision; the caller
    must authenticate the UID and use a dedicated test Firestore database.
    Neither a client price nor a provider plan/merchant identifier is accepted.
    No provider integration or payment/access mutation is reachable here.
    """
    if sandbox_enabled is not True:
        raise CheckoutDisabled("Sandbox checkout reservation disabled")
    if (
        not isinstance(uid, str)
        or not 1 <= len(uid) <= 128
        or not uid.strip()
        or uid in {".", ".."}
        or uid.startswith("__") and uid.endswith("__")
        or "/" in uid
        or not uid.isprintable()
        or not isinstance(idempotency_key, str)
        or not _IDEMPOTENCY_KEY.fullmatch(idempotency_key)
        or not isinstance(channel, str)
        or channel not in _CHANNEL_PROVIDER
        or not isinstance(product_id, str)
        or product_id not in ALLOWED_SUBSCRIPTIONS
    ):
        raise ValueError("Invalid checkout reservation inputs")

    # Scope by authenticated owner; keep the raw client key out of storage.
    scope = json.dumps([uid, idempotency_key], ensure_ascii=True, separators=(",", ":"))
    intent_id = hashlib.sha256(scope.encode("ascii")).hexdigest()
    proposed = {
        "owner": uid,
        "product_id": product_id,
        "channel": channel,
        "provider": _CHANNEL_PROVIDER[channel],
        "mode": "test",
        "status": "reserved",
    }
    result = {"intent_id": intent_id, **{key: value for key, value in proposed.items() if key != "owner"}}

    def operation():
        user_ref = db.collection("users").document(uid)
        intent_ref = db.collection("billing_checkout_intents").document(intent_id)

        @firestore.transactional
        def reserve(tx):
            user = user_ref.get(transaction=tx)
            user_data = (user.to_dict() or {}) if user.exists else {}
            enforce_active_access(user_data)
            if user_data.get("provider") != "firebase":
                raise PermissionError("Account access restricted")
            existing = intent_ref.get(transaction=tx)
            if existing.exists:
                prior = existing.to_dict()
                if (
                    not isinstance(prior, dict)
                    or set(prior) != set(proposed) | {"created_at"}
                    or any(prior[key] != value for key, value in proposed.items())
                    or not isinstance(prior["created_at"], datetime)
                    or prior["created_at"].utcoffset() is None
                ):
                    raise CheckoutConflict("Checkout reservation conflicts")
                return result
            tx.set(intent_ref, {**proposed, "created_at": firestore.SERVER_TIMESTAMP})
            return result

        # Only a confirmed-aborted transaction can retry. An ambiguous commit
        # is surfaced; the original key must be reconciled before reuse.
        return _commit_with_contention_retry(db, reserve)

    return await asyncio.to_thread(operation)
