"""Checkout intent reservation tests: no provider calls, checkout, or access."""

import asyncio
import os
from copy import deepcopy
from datetime import datetime
from unittest.mock import Mock
from uuid import uuid4

import firebase_admin
import pytest
from firebase_admin import firestore
from google.api_core.exceptions import DeadlineExceeded
from test_firestore_backend import (
    EmulatorCredentials,
    InMemoryFirestore,
    exercise,
    seed_user,
    transactional,
)

from app.billing_checkout_intent import (
    CheckoutConflict,
    CheckoutDisabled,
    reserve_sandbox_checkout_intent,
)

UID = "learner-checkout"
KEY = "synthetic_request_key_01"
PRODUCT = "tayar_pro_monthly"


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr(firestore, "transactional", transactional)
    return InMemoryFirestore()


def reserve(database, **overrides):
    params = {
        "uid": UID,
        "idempotency_key": KEY,
        "channel": "direct_apk",
        "product_id": PRODUCT,
        "sandbox_enabled": True,
    }
    return exercise(reserve_sandbox_checkout_intent(database, **{**params, **overrides}))


def test_disabled_default_never_touches_firestore():
    with pytest.raises(CheckoutDisabled):
        exercise(reserve_sandbox_checkout_intent(
            None, uid=UID, idempotency_key=KEY, channel="direct_apk", product_id=PRODUCT
        ))
    with pytest.raises(CheckoutDisabled):
        reserve(None, sandbox_enabled=1)


def test_reserved_intent_is_stable_and_does_not_grant_or_charge(db):
    seed_user(db, UID)
    user_before = deepcopy(db.records)
    intent = reserve(db)
    assert intent == reserve(db)
    assert intent == {
        "intent_id": intent["intent_id"],
        "status": "reserved",
        "provider": "razorpay",
        "channel": "direct_apk",
        "product_id": PRODUCT,
        "mode": "test",
    }
    assert len(intent["intent_id"]) == 64
    new_records = {path: data for path, data in db.records.items() if path not in user_before}
    assert len(new_records) == 1
    record = new_records[("billing_checkout_intents", intent["intent_id"])]
    assert set(record) == {"owner", "product_id", "channel", "provider", "mode", "status", "created_at"}
    assert record["owner"] == UID
    assert isinstance(record["created_at"], datetime)
    assert KEY not in repr(new_records)
    assert db.records[("users", UID)] == user_before[("users", UID)]


@pytest.mark.parametrize("override", [
    {"product_id": "tayar_pro_yearly"}, {"channel": "play"}, {"channel": "web"},
])
def test_same_key_conflicting_request_never_overwrites(db, override):
    seed_user(db, UID)
    reserve(db)
    before = deepcopy(db.records)
    with pytest.raises(CheckoutConflict):
        reserve(db, **override)
    assert db.records == before


@pytest.mark.parametrize("channel,provider", [
    ("play", "google_play"), ("direct_apk", "razorpay"), ("web", "razorpay")
])
def test_provider_binding_is_derived_from_distribution(db, channel, provider):
    seed_user(db, UID)
    assert reserve(db, channel=channel)["provider"] == provider


def test_idempotency_is_scoped_to_owner(db):
    seed_user(db, UID)
    seed_user(db, "different-learner")
    first = reserve(db)
    second = reserve(db, uid="different-learner")
    assert first["intent_id"] != second["intent_id"]
    assert first == reserve(db)


@pytest.mark.parametrize("override", [
    {"uid": ""}, {"uid": "a/b"}, {"uid": ".."}, {"uid": "x" * 129}, {"uid": "a\x00b"},
    {"channel": []}, {"channel": "alternative_play"}, {"product_id": "unknown"},
    {"product_id": []}, {"idempotency_key": "bad"}, {"idempotency_key": "a" * 129},
    {"idempotency_key": "abcdefghijklmnop "}, {"idempotency_key": None},
])
def test_invalid_untrusted_input_rejected_before_database_access(override):
    with pytest.raises(ValueError):
        reserve(None, **override)


@pytest.mark.parametrize("state", ["deletion_pending", "recovery_review", "suspended", None])
def test_retries_require_current_active_access(db, state):
    seed_user(db, UID)
    reserve(db)
    seed_user(db, UID, access_state=state)
    before = deepcopy(db.records)
    with pytest.raises(PermissionError):
        reserve(db)
    assert db.records == before


def test_missing_or_non_firebase_account_cannot_reserve(db):
    with pytest.raises(PermissionError):
        reserve(db)
    seed_user(db, UID, provider="supabase")
    with pytest.raises(PermissionError):
        reserve(db)
    assert not any(path[0] == "billing_checkout_intents" for path in db.records)


def test_corrupt_or_unrecognized_intent_fails_closed(db):
    seed_user(db, UID)
    intent = reserve(db)
    path = ("billing_checkout_intents", intent["intent_id"])
    db.records[path]["status"] = "paid"
    before = deepcopy(db.records)
    with pytest.raises(CheckoutConflict):
        reserve(db)
    assert db.records == before


def test_ambiguous_commit_is_not_automatically_retried(db, monkeypatch):
    seed_user(db, UID)
    original_transaction = db.transaction

    def transaction():
        tx = original_transaction()
        original_commit = tx.commit

        def ambiguous_commit():
            original_commit()
            raise DeadlineExceeded("synthetic ambiguous commit")

        tx.commit = ambiguous_commit
        return tx

    mocked = Mock(side_effect=transaction)
    with monkeypatch.context() as patcher:
        patcher.setattr(db, "transaction", mocked)
        with pytest.raises(DeadlineExceeded):
            reserve(db)
    assert mocked.call_count == 1
    records = [path for path in db.records if path[0] == "billing_checkout_intents"]
    assert len(records) == 1
    # The same key reconciles the persisted reservation; no new intent is made.
    assert reserve(db)["intent_id"] == records[0][1]


@pytest.mark.skipif(not os.getenv("FIRESTORE_EMULATOR_HOST"), reason="Firestore loopback emulator not running")
def test_real_checkout_intent_concurrent_replay_and_conflict():
    """Real SDK races run only on the dedicated loopback Firestore emulator."""
    assert os.environ.get("FIRESTORE_EMULATOR_HOST") == "127.0.0.1:8080"
    assert os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") == "127.0.0.1:9099"
    assert os.environ.get("FIREBASE_PROJECT_ID") == "demo-tayar-auth"
    assert not os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    assert not os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    run_id = uuid4().hex
    app = firebase_admin.initialize_app(EmulatorCredentials(), {"projectId": "demo-tayar-auth"}, name=run_id)
    database = firestore.client(app=app)
    owner = f"checkout-{run_id}"
    clean_ids = []
    seed_user(database, owner)

    async def race(key, products):
        return await asyncio.gather(*(
            reserve_sandbox_checkout_intent(
                database, uid=owner, idempotency_key=key, channel="direct_apk",
                product_id=product, sandbox_enabled=True,
            )
            for product in products
        ), return_exceptions=True)

    try:
        identical = asyncio.run(race(f"same-{run_id}", [PRODUCT] * 4))
        assert all(isinstance(result, dict) for result in identical), identical
        clean_ids.append(identical[0]["intent_id"])
        assert all(result == identical[0] for result in identical)
        conflicting = asyncio.run(race(f"diff-{run_id}", [PRODUCT, "tayar_pro_yearly"]))
        found = [result for result in conflicting if isinstance(result, dict)]
        assert len(found) == 1, conflicting
        clean_ids.append(found[0]["intent_id"])
        assert sum(isinstance(result, CheckoutConflict) for result in conflicting) == 1
    finally:
        for intent_id in clean_ids:
            database.collection("billing_checkout_intents").document(intent_id).delete()
        database.collection("users").document(owner).delete()
        database.close()
        firebase_admin.delete_app(app)
