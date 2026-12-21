"""Transport-level regressions for the retained legacy provider adapter.

Firestore is the sole supported runtime backend. The explicit test-only
switch below exercises still-retained migration contracts without restoring
a runtime fallback or contacting production providers.
"""
import base64
import json
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi.testclient import TestClient

from app import firebase_auth, identity, main

USER = "11111111-1111-4111-8111-111111111111"
OTHER_USER = "22222222-2222-4222-8222-222222222222"
QUESTION = "33333333-3333-4333-8333-333333333333"
IDEMPOTENCY = "44444444-4444-4444-8444-444444444444"
TOKEN = {"Authorization": "Bearer fixture-token"}
ANSWER_HEADERS = {**TOKEN, "Idempotency-Key": IDEMPOTENCY}
LINK_HEADERS = {**TOKEN, "X-Legacy-Supabase-Token": "fixture-legacy-token"}
ANSWER = {"answer_given": "B", "elapsed_ms": 1500, "confidence": 3}
PUBLIC = {
    "id": QUESTION, "exam_id": "rrb_ntpc", "topic_id": "math",
    "question_text": "2+2?", "options": ["3", "4", "5", "6"],
    "source_document": "fixture.pdf", "source_page": 1,
    "answer_key": "B", "solution_steps": ["Add the operands."],
    "active": True, "source_verified": True,
}
ATTEMPT = {
    "question_id": QUESTION, "answer_given": "B", "elapsed_ms": 1500,
    "is_correct": True, "created_at": "2026-01-01T00:00:00Z",
    "questions": {
        "exam_id": "rrb_ntpc", "topic_id": "math", "question_text": "2+2?",
        "source_document": "fixture.pdf", "source_page": 1,
        "answer_key": "B", "topics": {"name": "Math", "slug": "math"},
    },
}


def reply(status=200, payload=None, **headers):
    # Long retry hints keep error-contract checks fast without disabling the
    # production bounded retry logic for safe reads.
    if status >= 400:
        headers.setdefault("Retry-After", "999")
    return httpx.Response(status, json=payload, headers=headers)


@pytest.fixture
def transport(monkeypatch):
    monkeypatch.setattr(main, "firestore_enabled", lambda: False)
    monkeypatch.setattr(identity, "firestore_enabled", lambda: False)
    monkeypatch.setenv("SUPABASE_URL", "https://adapter.example.invalid")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "fixture-anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fixture-service")
    monkeypatch.setenv("ACCOUNT_ACCESS_ENFORCED", "true")
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "false")
    monkeypatch.delenv("IDENTITY_TOMBSTONE_KEY", raising=False)
    calls = []
    routes = {
        ("GET", "/auth/v1/user"): lambda req: reply(payload={"id": USER}),
        ("GET", "/rest/v1/app_users"): lambda req: reply(payload=[{"access_state": "active"}]),
        ("GET", "/rest/v1/user_identities"): lambda req: reply(payload=[{"app_user_id": USER}]),
    }

    def handler(request):
        calls.append(request)
        assert request.url.host == "adapter.example.invalid"
        if request.url.path == "/auth/v1/user":
            assert request.headers["apikey"] == "fixture-anon"
            assert request.headers["authorization"] in ("Bearer fixture-token", "Bearer fixture-legacy-token")
        elif request.url.path == "/auth/v1/token":
            assert request.headers["apikey"] == "fixture-anon"
        else:
            assert request.headers["apikey"] == "fixture-service"
            assert request.headers["authorization"] == "Bearer fixture-service"
        callback = routes[(request.method, request.url.path)]
        return callback(request)

    @asynccontextmanager
    async def pool(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as upstream:
            yield upstream

    monkeypatch.setattr(main, "pooled_http_client", pool)
    return TestClient(main.app, raise_server_exceptions=True), routes, calls


def install(routes, method, path, status=200, payload=None, **headers):
    routes[(method, path)] = lambda req: reply(status, payload, **headers)


@pytest.mark.parametrize("path,status,payload,dependency,detail", [
    ("exams", 503, {}, "supabase", "unavailable"),
    ("exams", 200, [], "supabase", "exam_not_seeded"),
    ("exams", 200, {"id": "rrb_ntpc"}, "supabase", "exam_not_seeded"),
    ("questions", 503, {}, "question_bank", "unavailable"),
    ("questions", 200, [], "question_bank", "empty"),
])
def test_migration_readiness_reports_specific_unavailable_dependencies(transport, path, status, payload, dependency, detail):
    client, routes, _ = transport
    install(routes, "GET", "/rest/v1/exams", payload=[{"id": "rrb_ntpc"}])
    install(routes, "GET", "/rest/v1/questions", payload=[{"id": QUESTION}])
    install(routes, "GET", "/rest/v1/" + path, status, payload)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"] == {dependency: detail}
    assert "fixture-service" not in response.text


def test_migration_readiness_validates_exam_and_published_bank(transport):
    client, routes, calls = transport
    install(routes, "GET", "/rest/v1/exams", payload=[{"id": "rrb_ntpc"}])
    install(routes, "GET", "/rest/v1/questions", payload=[{"id": QUESTION}])
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["dependencies"]["supabase"] == "connected"
    assert calls[-1].url.params["source_verified"] == "eq.true"
    assert calls[-1].url.params["active"] == "eq.true"


@pytest.mark.parametrize("path,dependency", [("exams", "supabase"), ("questions", "question_bank")])
def test_migration_readiness_rejects_non_json_success(transport, path, dependency):
    client, routes, _ = transport
    install(routes, "GET", "/rest/v1/exams", payload=[{"id": "rrb_ntpc"}])
    routes[("GET", "/rest/v1/" + path)] = lambda req: httpx.Response(200, content=b"private diagnostic")
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"] == {dependency: "invalid_response"}
    assert "private diagnostic" not in response.text


@pytest.mark.parametrize("guarded", [False, True])
def test_migration_onboarding_uses_only_verified_subject(transport, monkeypatch, guarded):
    client, routes, calls = transport
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", lambda token, *, check_revoked: {"uid": "verified-firebase-subject"})
    rpc = "provision_firebase_identity"
    if guarded:
        monkeypatch.setenv("IDENTITY_TOMBSTONE_KEY", base64.urlsafe_b64encode(b"a" * 32).decode())
        monkeypatch.setenv("IDENTITY_TOMBSTONE_KEY_VERSION", "v2")
        rpc += "_guarded"
    install(routes, "POST", "/rest/v1/rpc/" + rpc, payload=USER)
    response = client.post("/v1/auth/onboard", headers=TOKEN, json={})
    assert response.status_code == 200
    assert response.json() == {"learner_id": USER}
    assert response.headers["cache-control"] == "private, no-store"
    assert len(calls) == 1
    body = json.loads(calls[0].content)
    assert body["p_firebase_subject"] == "verified-firebase-subject"
    if guarded:
        assert body["p_key_version"] == "v2"
        assert len(body["p_subject_fingerprint"]) == 64
    else:
        assert set(body) == {"p_firebase_subject"}


@pytest.mark.parametrize("status,payload,expected", [
    (403, {"code": "PT403"}, 403), (403, {"code": "other"}, 503),
    (500, {"private": "diagnostic"}, 503), (200, {"id": USER}, 502),
])
def test_migration_onboarding_denies_restrictions_and_invalid_mapping(transport, monkeypatch, status, payload, expected):
    client, routes, calls = transport
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", lambda token, *, check_revoked: {"uid": "verified-subject"})
    install(routes, "POST", "/rest/v1/rpc/provision_firebase_identity", status, payload)
    response = client.post("/v1/auth/onboard", headers=TOKEN, json={})
    assert response.status_code == expected
    assert len(calls) == 1  # never replay an identity mutation
    assert "diagnostic" not in response.text


@pytest.mark.parametrize("status,payload,expected", [
    (400, {}, 409), (409, {}, 409), (403, {"code": "PT403"}, 403),
    (403, {}, 503), (401, {}, 503), (500, {"private": "diagnostic"}, 502),
])
def test_account_link_maps_database_failures_without_replaying_mutations(transport, monkeypatch, status, payload, expected):
    client, routes, calls = transport
    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", lambda token, *, check_revoked: {"uid": "verified-subject"})
    install(routes, "POST", "/rest/v1/rpc/link_firebase_identity", status, payload)
    response = client.post("/v1/auth/link", headers=LINK_HEADERS)
    assert response.status_code == expected
    assert sum(req.method == "POST" for req in calls) == 1
    assert "diagnostic" not in response.text


@pytest.mark.parametrize("status,payload,expected", [
    (400, {}, 401), (401, {}, 401), (429, {}, 503),
    (503, {}, 502), (307, {}, 502), (200, {}, 502),
    (200, {"access_token": "new-access", "refresh_token": "new-refresh"}, 200),
])
def test_migration_refresh_status_and_complete_token_pair(transport, status, payload, expected):
    client, routes, calls = transport
    install(routes, "POST", "/auth/v1/token", status, payload)
    response = client.post("/v1/auth/refresh", json={"refresh_token": "fixture-refresh"})
    assert response.status_code == expected
    assert len(calls) == 1
    assert calls[0].url.params["grant_type"] == "refresh_token"
    assert json.loads(calls[0].content) == {"refresh_token": "fixture-refresh"}
    if status == 429:
        assert response.headers["retry-after"] == "999"
    if expected == 200:
        assert response.json() == payload
    assert "fixture-anon" not in response.text


def test_migration_refresh_rejects_non_json(transport):
    client, routes, _ = transport
    routes[("POST", "/auth/v1/token")] = lambda req: httpx.Response(200, content=b"private diagnostic")
    response = client.post("/v1/auth/refresh", json={"refresh_token": "fixture-refresh"})
    assert response.status_code == 502
    assert "private diagnostic" not in response.text


@pytest.mark.parametrize("count,rows,query,expected", [
    ("0-0/1", [PUBLIC], "", 200),
    ("*/0", [], "", 200),
    ("*/10", [], "?offset=10", 200),
    ("0-0/*", [PUBLIC], "", 502),
    ("0-0/0", [PUBLIC], "", 502),
    ("*/10", [], "", 502),
])
def test_migration_question_pages_verify_count_and_hide_answers(transport, count, rows, query, expected):
    client, routes, calls = transport
    install(routes, "GET", "/rest/v1/questions", payload=rows, **{"Content-Range": count})
    response = client.get("/v1/questions" + query)
    assert response.status_code == expected
    assert calls[0].url.params["source_verified"] == "eq.true"
    assert calls[0].url.params["active"] == "eq.true"
    if expected == 200:
        assert response.json()["total_count"] == int(count.split("/")[-1])
        assert "answer_key" not in response.text and "solution_steps" not in response.text


@pytest.mark.parametrize("count,expected", [("0-0/20", "weak_topic_focus"), ("0-0/1", "mixed_baseline"), ("bad", "mixed_baseline")])
def test_migration_adaptive_pages_scope_history_and_require_sufficient_topic_bank(transport, count, expected):
    client, routes, calls = transport
    history = [{**ATTEMPT, "is_correct": False, "question_id": f"fixture-question-{i}"} for i in range(3)]
    install(routes, "GET", "/rest/v1/attempts", payload=history)
    install(routes, "GET", "/rest/v1/topics", payload=[{"id": "math"}])
    def questions(req):
        if req.url.params["select"] == "id":
            assert req.url.params["topic_id"] == "eq.math"
            return reply(payload=[{"id": QUESTION}], **{"Content-Range": count})
        assert ("topic_id" in req.url.params) == (expected == "weak_topic_focus")
        return reply(payload=[PUBLIC], **{"Content-Range": "0-0/20"})
    routes[("GET", "/rest/v1/questions")] = questions
    response = client.get("/v1/questions?limit=2", headers=TOKEN)
    assert response.status_code == 200
    assert response.json()["strategy"] == expected
    read = next(req for req in calls if req.url.path == "/rest/v1/attempts")
    assert read.url.params["user_id"] == "eq." + USER
    assert read.url.params["questions.exam_id"] == "eq.rrb_ntpc"
    assert "answer_key" not in response.text


@pytest.mark.parametrize("changes,expected", [
    ({"answer_key": "X"}, 502), ({"solution_steps": [42]}, 502),
    ({"source_document": ""}, 502), ({"source_page": ""}, 502),
])
def test_migration_answer_requires_verified_source_before_write(transport, changes, expected):
    client, routes, calls = transport
    install(routes, "GET", "/rest/v1/questions", payload=[{**PUBLIC, **changes}])
    response = client.post(f"/v1/questions/{QUESTION}/answer", headers=ANSWER_HEADERS, json=ANSWER)
    assert response.status_code == expected
    assert not any(req.method == "POST" for req in calls)


@pytest.mark.parametrize("mode,expected", [
    ("fresh", 200), ("duplicate", 200), ("conflict", 409),
    ("missing", 503), ("wrong-owner", 502), ("blocked", 403),
])
def test_migration_attempt_write_and_retry_are_owner_bound(transport, mode, expected):
    client, routes, calls = transport
    install(routes, "GET", "/rest/v1/questions", payload=[PUBLIC])
    saved = {"user_id": USER, "question_id": QUESTION, "idempotency_key": IDEMPOTENCY,
             "is_correct": True, **ANSWER}
    def write(req):
        assert json.loads(req.content) == saved
        assert req.url.params["on_conflict"] == "user_id,idempotency_key"
        if mode == "blocked":
            return reply(403, {})
        if mode == "wrong-owner":
            return reply(payload=[{**saved, "user_id": OTHER_USER}])
        return reply(201, [saved] if mode == "fresh" else [])
    routes[("POST", "/rest/v1/attempts")] = write
    def existing(req):
        assert req.url.params["user_id"] == "eq." + USER
        assert req.url.params["idempotency_key"] == "eq." + IDEMPOTENCY
        if mode == "missing":
            return reply(payload=[])
        return reply(payload=[{**saved, "answer_given": "A" if mode == "conflict" else "B"}])
    routes[("GET", "/rest/v1/attempts")] = existing
    response = client.post(f"/v1/questions/{QUESTION}/answer", headers=ANSWER_HEADERS, json=ANSWER)
    assert response.status_code == expected
    assert sum(req.method == "POST" for req in calls) == 1
    if expected == 200:
        assert response.json()["answer_key"] == "B"
        assert response.json()["saved"] is True
        assert response.json()["is_correct"] is True


@pytest.mark.parametrize("endpoint", ["history", "summary"])
@pytest.mark.parametrize("mode", ["valid", "invalid", "rejected", "unavailable"])
def test_migration_attempt_reads_validate_upstream_and_scope_owner(transport, endpoint, mode):
    client, routes, calls = transport
    if mode == "rejected":
        install(routes, "GET", "/rest/v1/attempts", 403, {})
    elif mode == "unavailable":
        install(routes, "GET", "/rest/v1/attempts", 503, {"private": "diagnostic"})
    else:
        install(routes, "GET", "/rest/v1/attempts", payload=[ATTEMPT if mode == "valid" else {**ATTEMPT, "is_correct": 1}])
    response = client.get("/v1/attempts/" + endpoint, headers=TOKEN)
    assert response.status_code == (200 if mode == "valid" else 502)
    assert calls[-1].url.params["user_id"] == "eq." + USER
    assert calls[-1].url.params["questions.exam_id"] == "eq.rrb_ntpc"
    assert "answer_key" not in response.text and "diagnostic" not in response.text
    if mode == "valid" and endpoint == "summary":
        assert response.json()["overall_accuracy_pct"] == 100.0
    if mode == "valid" and endpoint == "history":
        assert response.json()["attempts"][0]["question_id"] == QUESTION


@pytest.mark.parametrize("rows,expected", [([], 404), ([{"solution_steps": [3]}], 502), ([{"solution_steps": []}], 200)])
def test_migration_hint_does_not_infer_without_valid_stored_solution(transport, rows, expected):
    client, routes, calls = transport
    install(routes, "GET", "/rest/v1/questions", payload=rows)
    response = client.post("/v1/ai/hint", headers=TOKEN, json={"question_id": QUESTION, "hint_level": "nudge"})
    assert response.status_code == expected
    assert calls[-1].url.params["source_verified"] == "eq.true"
    if expected == 200:
        assert response.json()["provider"] is None

def test_migration_hint_uses_stored_topic_for_nonempty_solution(transport, monkeypatch):
    client, routes, _ = transport
    steps = ["Add the operands."]
    install(routes, "GET", "/rest/v1/questions",
            payload=[{"solution_steps": steps, "topic_id": "math"}])
    expected_key = main._build_hint_cache_key(QUESTION, "nudge", steps, "math")
    cached = {"hint": "Add the operands.", "provider": "fixture"}

    def lookup(key):
        assert key == expected_key
        return cached

    monkeypatch.setattr(main, "_get_cached_hint", lookup)
    response = client.post("/v1/ai/hint", headers=TOKEN,
                           json={"question_id": QUESTION, "hint_level": "nudge"})
    assert response.status_code == 200
    assert response.json() == cached
