"""Razorpay subscription notification trust boundary and durable inbox.

This is server-only infrastructure, not an exposed checkout or fulfillment
endpoint. A signed event schedules authoritative reconciliation; it does not
grant access or establish that funds settled.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import re
from dataclasses import dataclass

from firebase_admin import firestore

from app.billing_ledger import _commit_with_contention_retry

MAX_BODY_BYTES = 256 * 1024
EVENT_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
ACCOUNT_ID = re.compile(r"acc_[A-Za-z0-9]{1,64}")
SUBSCRIPTION_ID = re.compile(r"sub_[A-Za-z0-9]{1,64}")
SIGNATURE = re.compile(r"[a-f0-9]{64}")
EVENT_TYPES = frozenset({
    "subscription.authenticated", "subscription.activated", "subscription.charged",
    "subscription.pending", "subscription.halted", "subscription.cancelled",
    "subscription.completed", "subscription.paused", "subscription.resumed",
    "subscription.updated",
})


class WebhookRejected(ValueError):
    """Invalid or conflicting provider notification."""


@dataclass(frozen=True)
class VerifiedEvent:
    event_id: str
    body_digest: str
    account_id: str
    subscription_id: str
    event_type: str


def verify_event(body: bytes, *, signature: str, event_id: str, secret: bytes,
                 expected_account: str) -> VerifiedEvent:
    """Authenticate raw bytes, validate scope, and discard payment/customer PII."""
    if (not isinstance(body, bytes) or not 0 < len(body) <= MAX_BODY_BYTES
            or not isinstance(signature, str) or not SIGNATURE.fullmatch(signature)
            or not isinstance(event_id, str) or not EVENT_ID.fullmatch(event_id)
            or not isinstance(secret, bytes) or len(secret) < 32
            or not isinstance(expected_account, str) or not ACCOUNT_ID.fullmatch(expected_account)):
        raise WebhookRejected("Invalid webhook inputs")
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise WebhookRejected("Invalid webhook signature")
    try:
        data = json.loads(body)
        account = data["account_id"]
        event = data["event"]
        subscription = data["payload"]["subscription"]["entity"]
        subscription_id = subscription["id"]
        if (data["entity"] != "event" or account != expected_account
                or not isinstance(event, str) or event not in EVENT_TYPES
                or subscription["entity"] != "subscription"
                or not isinstance(subscription_id, str) or not SUBSCRIPTION_ID.fullmatch(subscription_id)):
            raise WebhookRejected("Unsupported webhook scope")
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError, RecursionError):
        raise WebhookRejected("Malformed webhook") from None
    return VerifiedEvent(event_id, hashlib.sha256(body).hexdigest(), account, subscription_id, event)


async def enqueue_event(db, *, event: VerifiedEvent, mode: str) -> str:
    """Persist exactly one reconciliation request per signed body and event ID.

    The event ID header is not signed and cannot alone defend against replays.
    Both markers are committed atomically, scoped by merchant and test/live mode.
    No raw payload, signature, customer details or paid-access flags are stored.
    """
    if (mode not in ("test", "live") or not isinstance(event, VerifiedEvent)
            or not EVENT_ID.fullmatch(event.event_id) or not SIGNATURE.fullmatch(event.body_digest)
            or not ACCOUNT_ID.fullmatch(event.account_id)
            or not SUBSCRIPTION_ID.fullmatch(event.subscription_id) or event.event_type not in EVENT_TYPES):
        raise WebhookRejected("Invalid inbox inputs")
    scope = f"{mode}:{event.account_id}:"
    id_key = hashlib.sha256((scope + event.event_id).encode("ascii")).hexdigest()
    body_key = hashlib.sha256((scope + event.body_digest).encode("ascii")).hexdigest()

    def operation():
        marker = db.collection("razorpay_event_ids").document(id_key)
        inbox = db.collection("razorpay_event_inbox").document(body_key)

        @firestore.transactional
        def commit(tx):
            prior_id = marker.get(transaction=tx)
            prior_body = inbox.get(transaction=tx)
            if prior_id.exists:
                if (prior_id.to_dict() or {}).get("body_key") != body_key or not prior_body.exists:
                    raise WebhookRejected("Webhook event identifier conflicts")
                return "duplicate"
            if not prior_body.exists:
                tx.set(inbox, {"mode": mode, "account_id": event.account_id,
                               "subscription_id": event.subscription_id, "event_type": event.event_type,
                               "status": "pending", "received_at": firestore.SERVER_TIMESTAMP})
                tx.set(marker, {"body_key": body_key})
                return "queued"
            # The body has already been accepted. Never create extra markers for
            # altered event-ID headers on replayed signed payloads.
            return "duplicate"

        return _commit_with_contention_retry(db, commit)

    return await asyncio.to_thread(operation)
