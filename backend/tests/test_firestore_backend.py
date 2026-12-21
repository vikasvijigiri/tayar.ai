"""Unit tests at the Firestore SDK boundary plus isolated emulator acceptance.

The in-memory double deliberately models queued transaction writes and rejects
reads after writes. It is not a concurrency emulator; the final test exercises
real Firestore SDK transactions against a dedicated loopback demo project.
"""
import asyncio
import hashlib
import hmac
import json
import os
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import uuid4

import firebase_admin
import pytest
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials

from app import deletion_worker
from app import firestore_backend as repo
from app.billing_ledger import ReceiptConflict, record_verified_receipt, revoke_recorded_receipt
from app.content_cache import clear_content_caches
from app.play_billing import VerifiedSubscription
from app.razorpay_inbox import WebhookRejected, enqueue_event, verify_event


class Snapshot:
    def __init__(self, ref, value):
        self.reference = ref
        self.id = ref.id
        self.exists = value is not None
        self.value = deepcopy(value)

    def to_dict(self):
        return deepcopy(self.value)


class Document:
    def __init__(self, db, path):
        self.db = db
        self.path = path
        self.id = path[-1]

    @property
    def parent(self):
        return Collection(self.db, self.path[:-1])

    def collection(self, name):
        return Collection(self.db, (*self.path, name))

    def get(self, transaction=None):
        if transaction is not None:
            assert not transaction.writes, "Firestore requires reads before writes"
        return Snapshot(self, self.db.records.get(self.path))

    def set(self, data):
        self.db.records[self.path] = materialize(data)


class Collection:
    def __init__(self, db, path, ordering=None, start=0, size=None):
        self.db = db
        self.path = path
        self.ordering = ordering
        self.start = start
        self.size = size

    @property
    def parent(self):
        return Document(self.db, self.path[:-1]) if len(self.path) > 1 else None

    def document(self, name):
        return Document(self.db, (*self.path, name))

    def order_by(self, field, *, direction):
        assert direction == firestore.Query.DESCENDING
        return Collection(self.db, self.path, ordering=field, start=self.start, size=self.size)

    def offset(self, start):
        return Collection(self.db, self.path, self.ordering, start, self.size)

    def limit(self, size):
        return Collection(self.db, self.path, self.ordering, self.start, size)

    def stream(self):
        self.db.stream_calls[self.path] = self.db.stream_calls.get(self.path, 0) + 1
        rows = [
            Snapshot(Document(self.db, path), value)
            for path, value in self.db.records.items()
            if path[:-1] == self.path
        ]
        if self.ordering:
            rows.sort(key=lambda row: row.value[self.ordering], reverse=True)
        end = None if self.size is None else self.start + self.size
        return iter(rows[self.start:end])


def materialize(data):
    return {
        key: datetime.now(timezone.utc) if value is firestore.SERVER_TIMESTAMP else (
            value if value is firestore.DELETE_FIELD else deepcopy(value)
        )
        for key, value in data.items()
    }


class Transaction:
    def __init__(self, db):
        self.db = db
        self.writes = []

    def set(self, ref, data):
        self.writes.append((ref, materialize(data), False))

    def update(self, ref, data):
        self.writes.append((ref, materialize(data), True))

    def commit(self):
        result = deepcopy(self.db.records)
        for ref, value, update in self.writes:
            if update:
                for key, item in value.items():
                    if item is firestore.DELETE_FIELD:
                        result[ref.path].pop(key, None)
                    else:
                        result[ref.path][key] = item
            else:
                result[ref.path] = value
        self.db.records = result


class GroupQuery:
    def __init__(self, db, name):
        self.db = db
        self.name = name
        self.status = None
        self.size = None

    def where(self, field, operator, value):
        assert field == "status" and operator == "=="
        self.status = value
        return self

    def limit(self, size):
        self.size = size
        return self

    def stream(self):
        return iter([
            Snapshot(Document(self.db, path), value)
            for path, value in self.db.records.items()
            if path[-2] == self.name and value.get("status") == self.status
        ][:self.size])


class InMemoryFirestore:
    def __init__(self):
        self.records = {}
        self.stream_calls = {}

    def collection(self, name):
        return Collection(self, (name,))

    def collection_group(self, name):
        return GroupQuery(self, name)

    def transaction(self):
        return Transaction(self)


def transactional(function):
    def run(transaction):
        result = function(transaction)
        transaction.commit()
        return result
    return run


@pytest.fixture
def db(monkeypatch):
    database = InMemoryFirestore()
    monkeypatch.setattr(repo, "get_firestore_client", lambda: database)
    monkeypatch.setattr(firestore, "transactional", transactional)
    clear_content_caches()
    yield database
    clear_content_caches()


def exercise(coro):
    return asyncio.run(coro)


def question(**overrides):
    return {"exam_id": "rrb_ntpc", "topic_id": "math", "active": True,
            "source_verified": True, "question_text": "Synthetic question",
            "options": ["A", "B", "C", "D"], "answer_key": "A", **overrides}


def seed_question(db, qid, **overrides):
    db.collection("questions").document(qid).set(question(**overrides))


def seed_user(db, uid, **overrides):
    db.collection("users").document(uid).set({
        "provider": "firebase", "access_state": "active", "access_version": 0, **overrides,
    })


def test_firestore_backend_is_the_only_runtime_backend(monkeypatch):
    monkeypatch.delenv("DATA_BACKEND", raising=False)
    assert repo.is_enabled() is True
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    with pytest.raises(repo.FirestoreConfigurationError):
        repo.get_firestore_client()


def test_firestore_backend_requires_firebase_configuration(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "firestore")
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    with pytest.raises(repo.FirestoreConfigurationError):
        repo.get_firestore_client()


def test_onboarding_is_stable_and_rejects_untrusted_account_states(db):
    created = exercise(repo.ensure_user("learner-a"))
    assert created == {"id": "learner-a", "provider": "firebase", "access_state": "active", "access_version": 0}
    assert exercise(repo.ensure_user("learner-a")) == created
    assert exercise(repo.ensure_user("learner-b"))["id"] == "learner-b"
    seed_user(db, "legacy", provider="supabase")
    with pytest.raises(PermissionError, match="another provider"):
        exercise(repo.ensure_user("legacy"))
    seed_user(db, "locked", access_state="deletion_pending")
    before = deepcopy(db.records)
    with pytest.raises(PermissionError, match="restricted"):
        exercise(repo.ensure_user("locked"))
    with pytest.raises(ValueError, match="UID"):
        exercise(repo.ensure_user(" "))
    assert db.records == before


def test_concurrent_first_login_does_not_overwrite_lifecycle_lock(db, monkeypatch):
    """Simulate SDK retry after another transaction creates then locks the UID."""
    def retry_after_conflict(function):
        def invoke(tx):
            function(tx)  # initial missing-document read and queued create
            assert len(tx.writes) == 1
            seed_user(db, "learner-a", access_state="deletion_pending", access_version=1)
            # Firestore discards the conflicted transaction's queued writes and
            # reruns the body against the newest snapshot before committing.
            return transactional(function)(db.transaction())
        return invoke

    monkeypatch.setattr(firestore, "transactional", retry_after_conflict)
    with pytest.raises(PermissionError, match="restricted"):
        exercise(repo.ensure_user("learner-a"))
    state = db.collection("users").document("learner-a").get().to_dict()
    assert state["access_state"] == "deletion_pending" and state["access_version"] == 1


def test_onboarding_response_id_is_the_verified_document_id(db):
    seed_user(db, "owner", id="other-owner")
    assert exercise(repo.ensure_user("owner"))["id"] == "owner"


def test_question_reads_filter_paginate_and_cache_only_verified_content(db):
    seed_question(db, "q-z")
    seed_question(db, "q-a")
    seed_question(db, "q-b", topic_id="science")
    seed_question(db, "inactive", active=False)
    seed_question(db, "unverified", source_verified=False)
    seed_question(db, "other-exam", exam_id="other")
    result = exercise(repo.get_published_questions(exam_id="rrb_ntpc", limit=1, offset=1, topic_id="math"))
    assert [row["id"] for row in result] == ["q-z"]
    result[0]["answer_key"] = "D"
    cached = exercise(repo.get_published_questions(exam_id="rrb_ntpc", limit=1, offset=1, topic_id="math"))
    assert cached[0]["answer_key"] == "A"
    assert db.stream_calls[("questions",)] == 1
    assert exercise(repo.count_published_questions(exam_id="rrb_ntpc")) == 3
    assert exercise(repo.count_published_questions(exam_id="rrb_ntpc", topic_id="math")) == 2
    assert exercise(repo.count_published_questions(exam_id="rrb_ntpc", topic_id="math")) == 2
    assert exercise(repo.count_published_questions(exam_id="rrb_ntpc", topic_id="missing")) == 0
    assert exercise(repo.count_published_questions(exam_id="rrb_ntpc", topic_id="missing")) == 0
    assert db.stream_calls[("questions",)] == 4
    item = exercise(repo.get_question("q-a"))
    item["answer_key"] = "D"
    assert exercise(repo.get_question("q-a"))["answer_key"] == "A"
    for hidden in ("inactive", "unverified", "missing"):
        assert exercise(repo.get_question(hidden)) is None
    with pytest.raises(ValueError, match="Unsupported exam"):
        exercise(repo.count_published_questions(exam_id="other"))
    with pytest.raises(ValueError, match="Unsupported exam"):
        exercise(repo.get_published_questions(exam_id="other", limit=1))
    for limit, offset in ((0, 0), (51, 0), (1, -1)):
        with pytest.raises(ValueError, match="Invalid question page"):
            exercise(repo.get_published_questions(exam_id="rrb_ntpc", limit=limit, offset=offset))


def test_attempt_is_idempotent_and_bound_to_owner_and_session(db):
    seed_user(db, "learner-a")
    seed_user(db, "learner-b")
    seed_user(db, "locked", access_state="recovery_review")
    args = {"user_id": "learner-a", "question_id": "q-a", "idempotency_key": "attempt-1",
            "answer_given": "B", "is_correct": False, "elapsed_ms": 500, "confidence": 2}
    record, created = exercise(repo.save_attempt(**args))
    assert created is True and record["id"] == "attempt-1"
    repeated, created = exercise(repo.save_attempt(**args))
    assert created is False and repeated["user_id"] == "learner-a"
    assert repeated["answer_given"] == "B" and repeated["elapsed_ms"] == 500
    with pytest.raises(ValueError, match="different answer"):
        exercise(repo.save_attempt(**{**args, "answer_given": "A"}))
    with pytest.raises(ValueError, match="different answer"):
        exercise(repo.save_attempt(**{**args, "session_id": "different"}))
    with pytest.raises(PermissionError):
        exercise(repo.save_attempt(**{**args, "user_id": "locked"}))
    record_b, created_b = exercise(repo.save_attempt(**{**args, "user_id": "learner-b"}))
    assert created_b is True and record_b["user_id"] == "learner-b"
    rows = exercise(repo.list_attempts(user_id="learner-a"))
    assert [row["id"] for row in rows] == ["attempt-1"]
    assert [row["user_id"] for row in rows] == ["learner-a"]
    assert exercise(repo.list_attempts(user_id="learner-a", offset=1)) == []
    assert exercise(repo.list_attempts(user_id="locked")) == []


@pytest.mark.parametrize(("action", "status", "state"), [
    ("deletion", "pending", "deletion_pending"), ("recovery", "review", "recovery_review"),
])
def test_lifecycle_receipt_and_lock_are_committed_together(db, action, status, state):
    seed_user(db, "learner-a", access_version=9)
    seed_user(db, "learner-b")
    result = exercise(repo.create_lifecycle_request(user_id="learner-a", request_id="req-1", action=action))
    assert result == {"request_id": "req-1", "status": status}
    a = db.collection("users").document("learner-a")
    receipt = a.collection(f"{action}_requests").document("req-1").get().to_dict()
    assert a.get().to_dict()["access_state"] == state
    assert a.get().to_dict()["access_version"] == receipt["access_version"] == 10
    assert exercise(repo.create_lifecycle_request(user_id="learner-a", request_id="req-1", action=action)) == result
    with pytest.raises(PermissionError):
        exercise(repo.create_lifecycle_request(user_id="learner-a", request_id="req-2", action=action))
    assert not a.collection(f"{action}_requests").document("req-2").get().exists
    assert db.collection("users").document("learner-b").get().to_dict()["access_state"] == "active"
    with pytest.raises(ValueError, match="Unsupported lifecycle action"):
        exercise(repo.create_lifecycle_request(user_id="learner-b", request_id="req-1", action="invalid"))


def test_practice_session_can_resume_without_answer_key_or_cross_owner_leakage(db):
    seed_user(db, "learner-a")
    seed_user(db, "learner-b")
    seed_question(db, "q-b")
    seed_question(db, "q-a")
    session_args = {"user_id": "learner-a", "session_id": "session-a", "exam_id": "rrb_ntpc", "count": 2, "mode": "practice"}
    session = exercise(repo.create_practice_session(**session_args))
    assert session["question_ids"] == ["q-a", "q-b"]
    assert session["expires_at"] - session["created_at"] == timedelta(minutes=8)
    assert exercise(repo.create_practice_session(**session_args)) == session
    with pytest.raises(ValueError, match="another request"):
        exercise(repo.create_practice_session(**{**session_args, "count": 1}))
    assert exercise(repo.get_practice_session(user_id="learner-b", session_id="session-a")) is None
    assert exercise(repo.list_practice_sessions(user_id="learner-b")) == []
    assert exercise(repo.list_practice_sessions(user_id="learner-a"))[0]["id"] == "session-a"
    assert exercise(repo.list_practice_sessions(user_id="learner-a", offset=1)) == []
    answer_args = {"user_id": "learner-a", "session_id": "session-a", "question_id": "q-a",
                   "idempotency_key": "answer-1", "answer_given": "A", "elapsed_ms": 700}
    with pytest.raises(LookupError):
        exercise(repo.submit_practice_answer(**{**answer_args, "user_id": "learner-b"}))
    with pytest.raises(LookupError):
        exercise(repo.submit_practice_answer(**{**answer_args, "question_id": "wrong-question"}))
    assert exercise(repo.submit_practice_answer(**answer_args)) == {
        "id": "answer-1", "question_id": "q-a", "is_correct": True, "saved": True,
    }
    assert exercise(repo.submit_practice_answer(**answer_args))["id"] == "answer-1"
    with pytest.raises(ValueError, match="already answered"):
        exercise(repo.submit_practice_answer(**{**answer_args, "idempotency_key": "answer-new"}))
    unrelated = {"user_id": "learner-a", "question_id": "q-a", "idempotency_key": "unrelated",
                 "answer_given": "B", "is_correct": False, "elapsed_ms": 100, "confidence": None}
    exercise(repo.save_attempt(**unrelated))
    resumed = exercise(repo.get_practice_session(user_id="learner-a", session_id="session-a"))
    assert [row["id"] for row in resumed["answers"]] == ["answer-1"]
    assert all("answer_key" not in q for q in resumed["questions"])
    assert resumed["unavailable_question_count"] == 0
    second = {**answer_args, "question_id": "q-b", "idempotency_key": "answer-2", "answer_given": "B"}
    assert exercise(repo.submit_practice_answer(**second))["is_correct"] is False
    resumed = exercise(repo.get_practice_session(user_id="learner-a", session_id="session-a"))
    assert resumed["completed_at"] is not None
    assert set(resumed["answered_question_ids"]) == {"q-a", "q-b"}
    assert len(resumed["answers"]) == 2
    with pytest.raises(ValueError, match="session has ended"):
        exercise(repo.submit_practice_answer(**{**second, "idempotency_key": "answer-after-end"}))
    # A retried original request is still idempotent after completion.
    assert exercise(repo.submit_practice_answer(**second))["id"] == "answer-2"
    seed_question(db, "q-b", active=False)
    clear_content_caches()
    resumed = exercise(repo.get_practice_session(user_id="learner-a", session_id="session-a"))
    assert resumed["unavailable_question_count"] == 1
    assert [q["id"] for q in resumed["questions"]] == ["q-a"]
    with pytest.raises(LookupError, match="Verified question not found"):
        exercise(repo.submit_practice_answer(**second))


def test_revision_uses_latest_aged_incorrect_attempt_and_excludes_missing_questions(db):
    seed_user(db, "learner-a")
    seed_user(db, "learner-b")
    now = datetime.now(timezone.utc)
    for qid in ("due", "mastered", "new", "other-exam"):
        seed_question(db, qid, exam_id="other" if qid == "other-exam" else "rrb_ntpc")
    attempts = db.collection("users").document("learner-a").collection("attempts")
    for idx, (qid, correct, age) in enumerate([
        ("due", False, 48), ("mastered", False, 72), ("mastered", True, 2), ("new", False, 1),
        ("missing", False, 25), ("other-exam", False, 30),
    ]):
        attempts.document(f"attempt-{idx}").set({"question_id": qid, "is_correct": correct,
                                                  "created_at": now - timedelta(hours=age)})
    args = {"user_id": "learner-a", "session_id": "revision", "exam_id": "rrb_ntpc", "count": 10, "mode": "revision"}
    result = exercise(repo.create_practice_session(**args))
    assert result["question_ids"] == ["due"]
    with pytest.raises(LookupError, match="No eligible"):
        exercise(repo.create_practice_session(**{**args, "user_id": "learner-b"}))
    for overrides in ({"mode": "bad"}, {"count": 0}, {"count": 51}, {"exam_id": "other"}):
        with pytest.raises(ValueError, match="Invalid practice session"):
            exercise(repo.create_practice_session(**{**args, **overrides}))


def test_historical_session_can_be_viewed_but_cannot_accept_attempts(db):
    seed_user(db, "learner-a")
    seed_question(db, "q-a")
    created = datetime.now(timezone.utc) - timedelta(days=1)
    session_ref = db.collection("users").document("learner-a").collection("practice_sessions").document("old")
    session_ref.set({"question_ids": ["q-a"], "created_at": created})
    old = exercise(repo.get_practice_session(user_id="learner-a", session_id="old"))
    assert old["expires_at"] == created
    args = {"user_id": "learner-a", "session_id": "old", "question_id": "q-a", "idempotency_key": "x",
            "answer_given": "A", "is_correct": True, "elapsed_ms": 1, "confidence": None}
    with pytest.raises(ValueError, match="session has ended"):
        exercise(repo.save_attempt(**args))
    session_ref.set({"question_ids": ["q-a"], "expires_at": datetime.now(timezone.utc) + timedelta(minutes=1)})
    with pytest.raises(LookupError, match="Session or question not found"):
        exercise(repo.save_attempt(**{**args, "question_id": "q-other"}))
    with pytest.raises(LookupError, match="Session or question not found"):
        exercise(repo.save_attempt(**{**args, "session_id": "missing"}))
    seed_user(db, "learner-b")
    with pytest.raises(LookupError, match="Session or question not found"):
        exercise(repo.save_attempt(**{**args, "user_id": "learner-b"}))
    assert exercise(repo.list_attempts(user_id="learner-a")) == []


def deletion_ref(db, uid="learner-a", request_id="delete"):
    return db.collection("users").document(uid).collection("deletion_requests").document(request_id)


def test_expired_revocation_lease_is_recovered_without_touching_active_leases(db):
    seed_user(db, "learner-a", access_state="deletion_pending")
    now = datetime.now(timezone.utc)
    active = deletion_ref(db, request_id="active")
    expired = deletion_ref(db, request_id="expired")
    malformed = deletion_ref(db, request_id="malformed")
    active.set({"status": "revoking", "lease_id": "active-worker", "lease_expires_at": now + timedelta(minutes=3)})
    expired.set({"status": "revoking", "lease_id": "crashed-worker", "lease_expires_at": now - timedelta(seconds=1)})
    malformed.set({"status": "revoking", "lease_id": "unknown"})
    claim = deletion_worker._claim_firestore_request(db)
    assert claim["request_ref"].path == expired.path
    assert claim["lease_id"] != "crashed-worker"
    assert expired.get().to_dict()["lease_id"] == claim["lease_id"]
    assert expired.get().to_dict()["lease_expires_at"] > now
    assert active.get().to_dict()["lease_id"] == "active-worker"
    assert malformed.get().to_dict()["lease_id"] == "unknown"
    assert deletion_worker._claim_firestore_request(db) is None
    assert deletion_worker._finish_firestore_request(db, {**claim, "lease_id": "crashed-worker"}, True) is False
    assert expired.get().to_dict()["status"] == "revoking"
    assert deletion_worker._finish_firestore_request(db, claim, True) is True
    finished = expired.get().to_dict()
    assert finished["status"] == "revoked" and "lease_id" not in finished
    assert "lease_expires_at" not in finished
    assert deletion_worker._finish_firestore_request(db, claim, False) is False


@pytest.mark.parametrize("provider_fails", [False, True])
def test_firestore_worker_uses_current_lease_and_never_claims_erasure(db, monkeypatch, provider_fails):
    seed_user(db, "learner-a", access_state="deletion_pending")
    ref = deletion_ref(db)
    ref.set({"status": "pending"})
    fake_app = object()
    monkeypatch.setattr(deletion_worker, "get_firebase_app", lambda: fake_app)
    revoke = Mock(side_effect=RuntimeError("synthetic provider error") if provider_fails else None)
    monkeypatch.setattr(deletion_worker.auth, "revoke_refresh_tokens", revoke)
    unused_http = Mock()
    assert deletion_worker.run_once(unused_http, "", "") == ("pending" if provider_fails else "revoked")
    assert not unused_http.mock_calls
    revoke.assert_called_once_with("learner-a", app=fake_app)
    receipt = ref.get().to_dict()
    assert receipt["status"] == ("pending" if provider_fails else "revoked")
    assert "lease_id" not in receipt and "lease_expires_at" not in receipt
    assert receipt.get("last_error") == ("provider_revocation_unavailable" if provider_fails else None)
    assert db.collection("users").document("learner-a").get().to_dict()["access_state"] == "deletion_pending"
    if not provider_fails:
        assert deletion_worker.run_once(unused_http, "", "") == "idle"
        assert revoke.call_count == 1


def test_worker_does_not_report_success_after_lease_loss(db, monkeypatch):
    seed_user(db, "learner-a", access_state="deletion_pending")
    ref = deletion_ref(db)
    ref.set({"status": "pending"})
    monkeypatch.setattr(deletion_worker, "get_firebase_app", lambda: object())

    def lose_lease(*args, **kwargs):
        ref.set({"status": "revoking", "lease_id": "new-worker",
                 "lease_expires_at": datetime.now(timezone.utc) + timedelta(minutes=3)})

    monkeypatch.setattr(deletion_worker.auth, "revoke_refresh_tokens", lose_lease)
    assert deletion_worker.run_once(Mock(), "", "") == "unavailable"
    assert ref.get().to_dict()["lease_id"] == "new-worker"
    assert ref.get().to_dict()["status"] == "revoking"


class EmulatorCredentials(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()


@pytest.mark.skipif(not os.getenv("FIRESTORE_EMULATOR_HOST"), reason="Firestore loopback emulator not running")
def test_real_firestore_sdk_transactions_in_isolated_emulator(monkeypatch):
    # Never create cloud documents with this test. Anonymous credentials and
    # exact demo project/host checks are intentional fail-closed safeguards.
    assert os.environ.get("FIRESTORE_EMULATOR_HOST") == "127.0.0.1:8080"
    assert os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") == "127.0.0.1:9099"
    assert os.environ.get("FIREBASE_PROJECT_ID") == "demo-tayar-auth"
    assert not os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    assert not os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    run_id = uuid4().hex
    app = firebase_admin.initialize_app(EmulatorCredentials(), {"projectId": "demo-tayar-auth"}, name=run_id)
    monkeypatch.setattr(repo, "get_firebase_app", lambda: app)
    clear_content_caches()
    db = repo.get_firestore_client()
    owner, stranger, qid = f"owner-{run_id}", f"stranger-{run_id}", f"question-{run_id}"
    try:
        assert exercise(repo.ensure_user(owner))["id"] == owner
        assert exercise(repo.ensure_user(stranger))["id"] == stranger
        seed_question(db, qid)
        assert exercise(repo.get_question(qid))["answer_key"] == "A"
        # An isolated CI project starts empty. The one verified question is
        # enough to exercise actual transactions without cloud or test secrets.
        session = exercise(repo.create_practice_session(user_id=owner, session_id="demo", exam_id="rrb_ntpc", count=1, mode="practice"))
        assert session["question_ids"] == [qid]
        args = {"user_id": owner, "session_id": "demo", "question_id": qid, "idempotency_key": "answer",
                "answer_given": "A", "elapsed_ms": 500}
        first = exercise(repo.submit_practice_answer(**args))
        assert first == exercise(repo.submit_practice_answer(**args))
        assert first["is_correct"] is True
        assert exercise(repo.get_practice_session(user_id=stranger, session_id="demo")) is None
        assert exercise(repo.list_attempts(user_id=stranger)) == []
        resumed = exercise(repo.get_practice_session(user_id=owner, session_id="demo"))
        assert len(resumed["answers"]) == 1 and resumed["completed_at"] is not None
        assert "answer_key" not in resumed["questions"][0]
        receipt = exercise(repo.create_lifecycle_request(user_id=owner, request_id="delete", action="deletion"))
        assert receipt == exercise(repo.create_lifecycle_request(user_id=owner, request_id="delete", action="deletion"))
        assert db.collection("users").document(owner).get().to_dict()["access_state"] == "deletion_pending"
        with pytest.raises(PermissionError):
            exercise(repo.ensure_user(owner))
        with pytest.raises(PermissionError):
            exercise(repo.save_attempt(user_id=owner, question_id=qid, idempotency_key="blocked",
                                       answer_given="A", is_correct=True, elapsed_ms=500, confidence=None))
        assert not db.collection("users").document(owner).collection("attempts").document("blocked").get().exists
        assert exercise(repo.ensure_user(stranger))["access_state"] == "active"
        claimed = deletion_worker._claim_firestore_request(db)
        assert claimed["user_ref"].id == owner
        # Simulate the lease expiring after a worker crash, then claim anew.
        claimed["request_ref"].update({"lease_expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
        replacement = deletion_worker._claim_firestore_request(db)
        assert replacement["lease_id"] != claimed["lease_id"]
        assert deletion_worker._finish_firestore_request(db, claimed, True) is False
        assert deletion_worker._finish_firestore_request(db, replacement, True) is True
        assert claimed["request_ref"].get().to_dict()["status"] == "revoked"
    finally:
        # Remove only this invocation's synthetic fixtures, not shared collections.
        db.recursive_delete(db.collection("users").document(owner))
        db.recursive_delete(db.collection("users").document(stranger))
        db.collection("questions").document(qid).delete()
        clear_content_caches()
        db.close()
        firebase_admin.delete_app(app)


def test_billing_journal_atomic_owner_binding_and_no_raw_token_or_access(db):
    seed_user(db, "learner-a")
    seed_user(db, "learner-b")
    now = datetime.now(timezone.utc)
    receipt = VerifiedSubscription("pro.monthly", now + timedelta(days=30), False, "a" * 64)
    def record(uid, item=receipt, at=now):
        return exercise(record_verified_receipt(db, uid=uid, receipt=item, observed_at=at))
    assert record("learner-a") == {"status": "recorded"}
    assert record("learner-a") == {"status": "unchanged"}
    with pytest.raises(ReceiptConflict):
        record("learner-b")
    with pytest.raises(ReceiptConflict):
        record("learner-a", replace(receipt, acknowledged=True))
    assert record("learner-a", replace(receipt, acknowledged=True), now + timedelta(seconds=1)) == {"status": "recorded"}
    assert record("learner-a") == {"status": "stale"}
    with pytest.raises(ReceiptConflict):
        record("learner-a", receipt, now + timedelta(seconds=2))
    stored = db.collection("billing_receipts").document(receipt.token_fingerprint).get().to_dict()
    assert stored["owner"] == "learner-a"
    assert stored["acknowledged"] is True
    assert set(stored) == {"owner", "product_id", "expires_at", "acknowledged", "observed_at", "revoked"}
    assert "entitlement" not in db.collection("users").document("learner-a").get().to_dict()
    assert exercise(revoke_recorded_receipt(db, fingerprint=receipt.token_fingerprint))
    assert exercise(revoke_recorded_receipt(db, fingerprint=receipt.token_fingerprint))
    with pytest.raises(ReceiptConflict):
        record("learner-a", replace(receipt, acknowledged=True), now + timedelta(seconds=3))
    assert exercise(revoke_recorded_receipt(db, fingerprint="b" * 64))


def test_billing_revocation_before_first_observation_is_terminal_and_minimal(db):
    seed_user(db, "learner-a")
    now = datetime.now(timezone.utc)
    receipt = VerifiedSubscription("pro.monthly", now + timedelta(days=30), True, "d" * 64)
    ref = db.collection("billing_receipts").document(receipt.token_fingerprint)
    assert not ref.get().exists
    assert exercise(revoke_recorded_receipt(db, fingerprint=receipt.token_fingerprint))
    terminal = ref.get().to_dict()
    assert set(terminal) == {"revoked", "revoked_at"}
    assert terminal["revoked"] is True
    assert isinstance(terminal["revoked_at"], datetime)
    assert exercise(revoke_recorded_receipt(db, fingerprint=receipt.token_fingerprint))
    assert ref.get().to_dict() == terminal
    with pytest.raises(ReceiptConflict, match="revoked"):
        exercise(record_verified_receipt(db, uid="learner-a", receipt=receipt, observed_at=now))
    assert ref.get().to_dict() == terminal
    assert db.collection("users").document("learner-a").get().to_dict() == {
        "provider": "firebase", "access_state": "active", "access_version": 0,
    }
    with pytest.raises(ValueError):
        exercise(revoke_recorded_receipt(db, fingerprint=None))


def test_billing_journal_rejects_locked_accounts_and_invalid_receipts(db):
    seed_user(db, "locked", access_state="deletion_pending")
    now = datetime.now(timezone.utc)
    receipt = VerifiedSubscription("pro.monthly", now + timedelta(days=1), True, "c" * 64)
    for owner in ("locked", "missing"):
        with pytest.raises(PermissionError):
            exercise(record_verified_receipt(db, uid=owner, receipt=receipt, observed_at=now))
    for item in (replace(receipt, token_fingerprint="bad"), replace(receipt, expires_at=now),
                 replace(receipt, product_id="invalid/product")):
        with pytest.raises(ValueError):
            exercise(record_verified_receipt(db, uid="locked", receipt=item, observed_at=now))
    with pytest.raises(ValueError):
        exercise(revoke_recorded_receipt(db, fingerprint="bad"))
    assert not db.collection("billing_receipts").document(receipt.token_fingerprint).get().exists


@pytest.mark.skipif(not os.getenv("FIRESTORE_EMULATOR_HOST"), reason="Firestore loopback emulator not running")
def test_real_billing_receipt_ownership_and_terminal_revocation_races():
    """Real transaction contention, not a mocked Firestore transaction retry."""
    # Never permit cloud access or a production service identity in this test.
    assert os.environ.get("FIRESTORE_EMULATOR_HOST") == "127.0.0.1:8080"
    assert os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") == "127.0.0.1:9099"
    assert os.environ.get("FIREBASE_PROJECT_ID") == "demo-tayar-auth"
    assert not os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    assert not os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    run_id = uuid4().hex
    app = firebase_admin.initialize_app(EmulatorCredentials(), {"projectId": "demo-tayar-auth"}, name=run_id)
    db = firestore.client(app=app)
    owners = (f"billing-a-{run_id}", f"billing-b-{run_id}")
    now = datetime.now(timezone.utc)
    receipt = VerifiedSubscription("pro.monthly", now + timedelta(days=30), False, run_id * 2)
    receipt_ref = db.collection("billing_receipts").document(receipt.token_fingerprint)
    unbound = replace(receipt, token_fingerprint=uuid4().hex * 2)
    unbound_ref = db.collection("billing_receipts").document(unbound.token_fingerprint)

    async def compete_for_receipt():
        return await asyncio.gather(*(
            record_verified_receipt(db, uid=owner, receipt=receipt, observed_at=now)
            for owner in owners
        ), return_exceptions=True)

    async def race_revocation(owner):
        return await asyncio.gather(
            record_verified_receipt(db, uid=owner, receipt=replace(receipt, acknowledged=True),
                                    observed_at=now + timedelta(seconds=1)),
            revoke_recorded_receipt(db, fingerprint=receipt.token_fingerprint),
            return_exceptions=True,
        )

    async def race_initial_observation():
        return await asyncio.gather(
            record_verified_receipt(db, uid=owners[0], receipt=unbound, observed_at=now),
            revoke_recorded_receipt(db, fingerprint=unbound.token_fingerprint),
            return_exceptions=True,
        )

    try:
        for owner in owners:
            seed_user(db, owner)
        initial, terminal_result = exercise(race_initial_observation())
        assert terminal_result is True
        assert initial == {"status": "recorded"} or isinstance(initial, ReceiptConflict), initial
        unbound_terminal = unbound_ref.get().to_dict()
        assert unbound_terminal["revoked"] is True
        if isinstance(initial, ReceiptConflict):
            assert set(unbound_terminal) == {"revoked", "revoked_at"}
        else:
            assert unbound_terminal["owner"] == owners[0]
        for owner in owners:
            with pytest.raises(ReceiptConflict, match="revoked"):
                exercise(record_verified_receipt(db, uid=owner, receipt=unbound,
                                                 observed_at=now + timedelta(seconds=1)))
        assert unbound_ref.get().to_dict() == unbound_terminal
        outcomes = exercise(compete_for_receipt())
        assert sum(result == {"status": "recorded"} for result in outcomes) == 1, outcomes
        assert sum(isinstance(result, ReceiptConflict) for result in outcomes) == 1, outcomes
        winner = owners[outcomes.index({"status": "recorded"})]
        loser = next(owner for owner in owners if owner != winner)
        stored = receipt_ref.get().to_dict()
        assert stored["owner"] == winner
        assert set(stored) == {"owner", "product_id", "expires_at", "acknowledged", "observed_at", "revoked"}
        with pytest.raises(ReceiptConflict):
            exercise(record_verified_receipt(db, uid=loser, receipt=receipt,
                                             observed_at=now + timedelta(seconds=1)))

        updated, revoked = exercise(race_revocation(winner))
        assert revoked is True
        assert updated == {"status": "recorded"} or isinstance(updated, ReceiptConflict), updated
        terminal = receipt_ref.get().to_dict()
        assert terminal["owner"] == winner and terminal["revoked"] is True
        assert isinstance(terminal["revoked_at"], datetime)
        with pytest.raises(ReceiptConflict):
            exercise(record_verified_receipt(db, uid=winner, receipt=replace(receipt, acknowledged=True),
                                             observed_at=now + timedelta(seconds=2)))
        assert receipt_ref.get().to_dict() == terminal
        assert exercise(revoke_recorded_receipt(db, fingerprint=receipt.token_fingerprint))
        assert receipt_ref.get().to_dict() == terminal
        # The receipt journal still must not grant an entitlement or modify a user.
        for owner in owners:
            assert db.collection("users").document(owner).get().to_dict() == {
                "provider": "firebase", "access_state": "active", "access_version": 0,
            }
    finally:
        receipt_ref.delete()
        unbound_ref.delete()
        for owner in owners:
            db.collection("users").document(owner).delete()
        db.close()
        firebase_admin.delete_app(app)


def razorpay_notification(*, event_id="event_1", subscription="sub_123", event_type="subscription.charged",
                          account="acc_123", secret=b"s" * 32):
    body = json.dumps({"entity": "event", "account_id": account, "event": event_type,
                       "payload": {"subscription": {"entity": {"entity": "subscription", "id": subscription,
                                                               "customer_email": "synthetic@example.invalid"}}}}).encode()
    signature = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return body, {"signature": signature, "event_id": event_id, "secret": secret,
                  "expected_account": "acc_123"}


def test_razorpay_raw_signature_and_scope():
    body, kwargs = razorpay_notification()
    verified = verify_event(body, **kwargs)
    assert verified.subscription_id == "sub_123"
    assert verified.body_digest == hashlib.sha256(body).hexdigest()
    with pytest.raises(WebhookRejected):
        verify_event(body + b" ", **kwargs)
    for changes in ({"signature": "x" * 64}, {"event_id": "../bad"}, {"secret": b"short"},
                    {"expected_account": "acc_other"}, {"signature": "0" * 64}):
        with pytest.raises(WebhookRejected):
            verify_event(body, **{**kwargs, **changes})
    for changes in ({"event_type": "payment.captured"}, {"subscription": "bad"}, {"account": "acc_other"}):
        invalid, args = razorpay_notification(**changes)
        with pytest.raises(WebhookRejected):
            verify_event(invalid, **args)
    malformed = b"{"
    with pytest.raises(WebhookRejected):
        verify_event(malformed, **{**kwargs, "signature": hmac.new(kwargs["secret"], malformed,
                                                                   hashlib.sha256).hexdigest()})


def test_razorpay_inbox_idempotency_and_test_live_isolation(db):
    body, kwargs = razorpay_notification()
    event = verify_event(body, **kwargs)
    assert exercise(enqueue_event(db, event=event, mode="test")) == "queued"
    assert exercise(enqueue_event(db, event=event, mode="test")) == "duplicate"
    assert exercise(enqueue_event(db, event=replace(event, event_id="other"), mode="test")) == "duplicate"
    body, kwargs = razorpay_notification(subscription="sub_other")
    with pytest.raises(WebhookRejected, match="conflicts"):
        exercise(enqueue_event(db, event=verify_event(body, **kwargs), mode="test"))
    assert len(db.records) == 2
    assert exercise(enqueue_event(db, event=event, mode="live")) == "queued"
    assert len(db.records) == 4
    with pytest.raises(WebhookRejected):
        exercise(enqueue_event(db, event=event, mode="unknown"))
    for path, record in db.records.items():
        if path[0] == "razorpay_event_inbox":
            assert record["status"] == "pending"
            assert set(record) == {"mode", "account_id", "subscription_id", "event_type", "status", "received_at"}


@pytest.mark.skipif(not os.getenv("FIRESTORE_EMULATOR_HOST"), reason="Firestore loopback emulator not running")
def test_real_razorpay_inbox_duplicate_delivery_race():
    assert os.environ.get("FIRESTORE_EMULATOR_HOST") == "127.0.0.1:8080"
    assert os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") == "127.0.0.1:9099"
    assert os.environ.get("FIREBASE_PROJECT_ID") == "demo-tayar-auth"
    assert not os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    assert not os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    run_id = uuid4().hex
    app = firebase_admin.initialize_app(EmulatorCredentials(), {"projectId": "demo-tayar-auth"}, name=run_id)
    db = firestore.client(app=app)
    body, kwargs = razorpay_notification(event_id=run_id, subscription="sub_" + run_id)
    event = verify_event(body, **kwargs)
    scope = f"test:{event.account_id}:"
    marker = db.collection("razorpay_event_ids").document(
        hashlib.sha256((scope + event.event_id).encode("ascii")).hexdigest())
    inbox = db.collection("razorpay_event_inbox").document(
        hashlib.sha256((scope + event.body_digest).encode("ascii")).hexdigest())

    async def duplicate_delivery():
        return await asyncio.gather(enqueue_event(db, event=event, mode="test"),
                                    enqueue_event(db, event=event, mode="test"))

    try:
        assert sorted(exercise(duplicate_delivery())) == ["duplicate", "queued"]
        assert inbox.get().to_dict()["status"] == "pending"
        assert marker.get().to_dict()["body_key"] == inbox.id
    finally:
        marker.delete()
        inbox.delete()
        firebase_admin.delete_app(app)
