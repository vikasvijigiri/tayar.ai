import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import firestore_backend, main
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_outbound_http_pool_between_tests():
    # Upstream tests replace httpx.AsyncClient with different test doubles.
    # Keep each test isolated from the process-wide production connection pools.
    main._HTTP_CLIENTS.clear()
    yield
    main._HTTP_CLIENTS.clear()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_config():
    r = client.get("/v1/config")
    assert r.status_code == 200
    assert r.json()["supported_exams"][0]["id"] == "rrb_ntpc"
    assert {"overall_accuracy", "last_5_accuracy", "weakness", "retention", "time_efficiency"} <= set(r.json()["adaptive_metrics"])


def test_public_courses_catalog_is_publish_safe():
    response = client.get("/v1/courses")
    assert response.status_code == 200
    payload = response.json()
    assert payload["schema_version"] == "courses.v1"
    assert {course["id"] for course in payload["courses"]} >= {"rrb_ntpc", "ssc_cgl", "ssc_chsl"}
    assert all(course["status"] in {"published", "catalogue"} for course in payload["courses"])
    assert next(course for course in payload["courses"] if course["id"] == "rrb_ntpc")["question_count"] > 0
    assert len({course["id"] for course in payload["courses"]}) == len(payload["courses"])
    planned = {course["id"]: course for course in payload["courses"] if course["status"] == "catalogue"}
    assert {"banking_foundation", "defence_foundation", "government_foundation", "reasoning_aptitude"} <= planned.keys()
    assert all(course["question_count"] == 0 for course in planned.values())
    assert {course["id"] for course in payload["courses"] if course["status"] == "published"} == {"rrb_ntpc"}

def test_config_cache_policy_and_request_id():
    request_id = "00000000-0000-4000-8000-000000000001"
    r = client.get("/v1/config", headers={"X-Request-ID": request_id})
    assert r.status_code == 200
    assert r.headers["X-Request-ID"] == request_id
    assert r.headers["Cache-Control"].startswith("public, max-age=300")

def test_cors_allows_idempotency_and_request_tracing_headers():
    response = client.options(
        "/v1/questions/00000000-0000-4000-8000-000000000001/answer",
        headers={
            "Origin": "https://app.tayar.ai",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,idempotency-key,x-request-id",
        },
    )
    assert response.status_code == 200
    allowed = response.headers.get("access-control-allow-headers", "").lower()
    assert "idempotency-key" in allowed
    assert "x-request-id" in allowed


def test_cors_rejects_untrusted_browser_origins():
    response = client.options(
        "/v1/questions",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_metrics_endpoint_is_prometheus_compatible(monkeypatch):
    monkeypatch.setenv("METRICS_BEARER_TOKEN", "test-scraper-token")
    client.get("/health")
    r = client.get("/metrics", headers={"Authorization": "Bearer test-scraper-token"})
    assert r.status_code == 200
    assert "text/plain" in r.headers["content-type"]
    assert "tayar_http_requests_total" in r.text
    assert "tayar_http_request_duration_seconds" in r.text

def test_metrics_endpoint_fails_closed_without_token(monkeypatch):
    monkeypatch.delenv("METRICS_BEARER_TOKEN", raising=False)
    response = client.get("/metrics")
    assert response.status_code == 404


def test_metrics_endpoint_rejects_invalid_token(monkeypatch):
    monkeypatch.setenv("METRICS_BEARER_TOKEN", "expected-token")
    response = client.get("/metrics", headers={"Authorization": "Bearer wrong-token"})
    assert response.status_code == 401


def test_verified_hint_cache_stores_and_returns_results():
    main._hint_cache.clear()
    result = {"provider": "groq", "hint": "Use the verified first step."}
    main._store_cached_hint("unit-test-hint", result)
    assert main._get_cached_hint("unit-test-hint") == result
    main._hint_cache.clear()


def test_hint_rate_limit_blocks_excess_inference():
    main._hint_requests.clear()
    user_id = "unit-test-rate-limit"
    for _ in range(main.HINT_RATE_LIMIT):
        assert main._consume_hint_request(user_id) is None
    retry_after = main._consume_hint_request(user_id)
    assert retry_after is not None and retry_after >= 1
    main._hint_requests.pop(user_id, None)


def test_exam_endpoints_reject_unsupported_exam_ids():
    for path in (
        "/v1/questions?exam_id=unsupported",
        "/v1/attempts/history?exam_id=unsupported",
        "/v1/attempts/summary?exam_id=unsupported",
    ):
        response = client.get(path)
        assert response.status_code == 422, (path, response.text)


def test_attempt_preview_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ENABLE_ATTEMPT_PREVIEW", raising=False)
    response = client.post("/v1/attempts/preview", json={
        "question_id": "demo", "topic_id": "percentages", "is_correct": False,
        "elapsed_ms": 12000, "confidence": 2
    })
    assert response.status_code == 404
    assert response.json()["detail"] == "Not found."


def test_attempt_preview_requires_explicit_opt_in_and_is_not_persisted(monkeypatch):
    monkeypatch.setenv("ENABLE_ATTEMPT_PREVIEW", "true")
    response = client.post("/v1/attempts/preview", json={
        "question_id": "demo", "topic_id": "percentages", "is_correct": False,
        "elapsed_ms": 12000, "confidence": 2
    })
    assert response.status_code == 200
    body = response.json()
    assert body["accepted"] is True
    assert body["persisted"] is False
    assert body["attempt"]["elapsed_ms"] == 12000
    assert body["note"] == "Preview only; this attempt was not saved."


def test_attempt_rejects_elapsed_time_over_one_hour(monkeypatch):
    monkeypatch.setenv("ENABLE_ATTEMPT_PREVIEW", "true")
    r = client.post("/v1/attempts/preview", json={
        "question_id": "demo", "topic_id": "percentages", "is_correct": False,
        "elapsed_ms": 3600001
    })
    assert r.status_code == 422


def test_attempt_rejects_invalid_confidence(monkeypatch):
    monkeypatch.setenv("ENABLE_ATTEMPT_PREVIEW", "true")
    r = client.post("/v1/attempts/preview", json={
        "question_id": "demo", "topic_id": "percentages", "is_correct": False,
        "elapsed_ms": 1000, "confidence": 6
    })
    assert r.status_code == 422


def test_hint_requires_verified_server_solution(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(side_effect=RuntimeError("private")))
    response = client.post("/v1/ai/hint", headers={"Authorization": "Bearer token"}, json={"question_id": "00000000-0000-4000-8000-000000000001", "hint_level": "nudge"})
    assert response.status_code == 503
    assert "private" not in response.text


def test_answer_rejects_nonexistent_multiple_choice_label():
    response = client.post(
        "/v1/questions/00000000-0000-4000-8000-000000000001/answer",
        headers={"Authorization": "Bearer fake", "Idempotency-Key": "00000000-0000-4000-8000-000000000002"},
        json={"answer_given": "E", "elapsed_ms": 1000},
    )
    assert response.status_code == 422


def test_upstream_json_contract_helpers_reject_wrong_shapes():
    class Response:
        def __init__(self, payload):
            self.payload = payload
        def json(self):
            return self.payload

    try:
        main._upstream_list(Response({"not": "a list"}), "invalid list")
    except main.HTTPException as exc:
        assert exc.status_code == 502
    else:
        raise AssertionError("Object payload was accepted as a list")

    try:
        main._upstream_object(Response([{"not": "an object"}]), "invalid object")
    except main.HTTPException as exc:
        assert exc.status_code == 502
    else:
        raise AssertionError("List payload was accepted as an object")


def test_public_question_contract_rejects_malformed_rows():
    valid = {
        "id": "q-1",
        "exam_id": "rrb_ntpc",
        "question_text": "A valid question?",
        "options": ["A) 1", "B) 2", "C) 3", "D) 4"],
        "source_document": "verified.pdf",
        "source_page": "12",
    }
    main._validate_public_questions([valid], "rrb_ntpc")

    malformed_cases = [
        ({**valid, "options": ["A) 1", "B) 2"]}, "invalid multiple-choice options"),
        ({**valid, "exam_id": "other"}, "wrong exam"),
        ({**valid, "question_text": " "}, "empty question wording"),
        ({**valid, "source_document": ""}, "missing source attribution"),
        ({**valid, "source_page": None}, "missing source-page attribution"),
        ([valid, dict(valid)], "duplicate question IDs"),
    ]
    for item, expected_detail in malformed_cases:
        try:
            main._validate_public_questions(item if isinstance(item, list) else [item], "rrb_ntpc")
        except main.HTTPException as exc:
            assert exc.status_code == 502
            assert expected_detail in exc.detail
        else:
            raise AssertionError(f"Malformed question was accepted: {expected_detail}")


def test_question_list_rejects_http_200_with_malformed_options(monkeypatch):
    question = {"id": "q1", "exam_id": "rrb_ntpc", "topic_id": "algebra", "topic_name": "Algebra", "question_text": "Question?", "options": ["1", "2", "3", "4"], "source_document": "verified.pdf", "source_page": "12", "answer_key": "B"}
    question["options"] = ["one"]
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[question]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=1))
    response = client.get("/v1/questions")
    assert response.status_code == 502


def test_question_answer_rejects_malformed_question_id():
    r = client.post("/v1/questions/not-a-uuid/answer", headers={"Authorization": "Bearer fake"}, json={
        "answer_given": "A",
        "elapsed_ms": 1000
    })
    assert r.status_code == 422


def test_legacy_email_password_routes_are_disabled():
    for path in ("/v1/auth/signup", "/v1/auth/signin"):
        response = client.post(path, json={"email": "learner@example.com", "password": "correct-horse-battery"})
        assert response.status_code == 404


def test_refresh_fails_closed_without_supabase_configuration(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    response = client.post("/v1/auth/refresh", json={"refresh_token": "refresh-token-value"})
    assert response.status_code == 410
    assert "Firebase" in response.json()["detail"]


def test_refresh_preserves_retryable_upstream_status_and_rejects_incomplete_session(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://db.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "test")
    response = client.post("/v1/auth/refresh", json={"refresh_token": "refresh-token-value"})
    assert response.status_code == 410
    assert "access_token" not in response.json()


def test_question_list_fails_closed_without_service_role_key(monkeypatch):
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(side_effect=RuntimeError("private")))
    response = client.get("/v1/questions")
    assert response.status_code == 503
    assert "private" not in response.text


def test_question_answer_requires_bearer_token():
    r = client.post("/v1/questions/00000000-0000-0000-0000-000000000001/answer", json={
        "answer_given": "A",
        "elapsed_ms": 12000
    })
    assert r.status_code == 401

def test_answer_requires_idempotency_key_after_authentication():
    r = client.post(
        "/v1/questions/00000000-0000-0000-0000-000000000001/answer",
        headers={"Authorization": "Bearer fake"},
        json={"answer_given": "A", "elapsed_ms": 1000},
    )
    assert r.status_code == 400
    assert "Idempotency-Key" in r.json()["detail"]


def test_question_answer_rejects_invalid_elapsed_time():
    r = client.post("/v1/questions/q1/answer", headers={"Authorization": "Bearer token"}, json={
        "answer_given": "A",
        "elapsed_ms": 3600001
    })
    assert r.status_code == 422


def test_attempt_summary_requires_bearer_token():
    r = client.get("/v1/attempts/summary")
    assert r.status_code == 401
    assert "Bearer" in r.json()["detail"]


def test_attempt_summary_fails_closed_without_supabase_configuration(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    r = client.get("/v1/attempts/summary", headers={"Authorization": "Bearer fake"})
    assert r.status_code == 503
    assert "not configured" in r.json()["detail"]


def test_hint_requires_bearer_token():
    r = client.post("/v1/ai/hint", json={
        "question_id": "00000000-0000-0000-0000-000000000001",
        "hint_level": "nudge"
    })
    assert r.status_code == 401


def test_readiness_fails_when_supabase_is_not_configured(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    r = client.get("/health/ready")
    assert r.status_code == 503
    assert r.json()["detail"]["status"] == "not_ready"


def test_question_list_allowlists_public_fields(monkeypatch):
    question = {"id": "q1", "exam_id": "rrb_ntpc", "topic_id": "algebra", "topic_name": "Algebra", "question_text": "Question?", "options": ["1", "2", "3", "4"], "source_document": "verified.pdf", "source_page": "12", "answer_key": "B"}
    question["solution_steps"] = ["secret"]
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[question]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=1))
    response = client.get("/v1/questions")
    assert response.status_code == 200
    assert "answer_key" not in response.text and "secret" not in response.text


def test_question_list_fails_closed_when_count_metadata_is_missing(monkeypatch):
    monkeypatch.setattr(main, "get_published_questions", AsyncMock(return_value=[]))
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=None))
    response = client.get("/v1/questions")
    assert response.status_code == 502


def test_attempt_row_contract_rejects_malformed_database_success_responses():
    valid = {
        "question_id": "q1",
        "is_correct": True,
        "elapsed_ms": 1000,
        "questions": {"topic_id": "math", "topics": {"name": "Algebra", "slug": "algebra"}},
    }
    main._validate_attempt_rows([valid])
    for malformed, detail in [
        ({**valid, "is_correct": "true"}, "invalid correctness value"),
        ({**valid, "elapsed_ms": "fast"}, "invalid elapsed time"),
        ({**valid, "question_id": None}, "without a question ID"),
        ({**valid, "questions": []}, "invalid question metadata"),
    ]:
        try:
            main._validate_attempt_rows([malformed])
        except main.HTTPException as exc:
            assert exc.status_code == 502
            assert detail in exc.detail
        else:
            raise AssertionError(f"Malformed attempt row was accepted: {detail}")


def test_attempt_summary_rejects_http_200_with_invalid_attempt_data(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "list_attempts", AsyncMock(return_value=[{"question_id": "q1", "is_correct": "bad", "elapsed_ms": 1}]))
    assert client.get("/v1/attempts/summary", headers={"Authorization": "Bearer token"}).status_code == 502


def test_attempt_summary_calculates_accuracy_speed_and_weak_topics():
    rows = [
        {"question_id": "q1", "is_correct": False, "elapsed_ms": 10000, "questions": {"topic_id": "math", "topics": {"name": "Algebra", "slug": "algebra"}}},
        {"question_id": "q1", "is_correct": True, "elapsed_ms": 8000, "questions": {"topic_id": "math", "topics": {"name": "Algebra", "slug": "algebra"}}},
        {"question_id": "q2", "is_correct": False, "elapsed_ms": 12000, "questions": {"topic_id": "math", "topics": {"name": "Algebra", "slug": "algebra"}}},
        {"question_id": "q3", "is_correct": True, "elapsed_ms": 5000, "questions": {"topic_id": "math", "topics": {"name": "Algebra", "slug": "algebra"}}},
        {"question_id": "q4", "is_correct": True, "elapsed_ms": 7000, "questions": {"topic_id": "percent", "topics": {"name": "Percentages", "slug": "percentages"}}},
    ]
    summary = main.summarize_attempt_rows(rows)
    assert summary["total_attempts"] == 5
    assert summary["overall_accuracy_pct"] == 60.0
    assert summary["last_5_accuracy_pct"] == 60.0
    assert summary["average_time_seconds"] == 8.4
    assert summary["repeat_accuracy_pct"] == 100.0
    assert summary["weakest_topic"]["topic"] == "Algebra"
    assert summary["weakest_topic"]["accuracy_pct"] == 50.0
    assert summary["topic_performance"][0]["slug"] == "algebra"


def test_attempt_summary_handles_no_attempts():
    summary = main.summarize_attempt_rows([])
    assert summary["total_attempts"] == 0
    assert summary["overall_accuracy_pct"] is None
    assert summary["last_5_accuracy_pct"] is None
    assert summary["average_time_seconds"] is None
    assert summary["repeat_accuracy_pct"] is None
    assert summary["weakest_topic"] is None


def test_answer_grades_from_server_key_and_saves_with_user_session(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"id": "q1", "exam_id": "rrb_ntpc", "topic_id": "algebra", "topic_name": "Algebra", "question_text": "Question?", "options": ["1", "2", "3", "4"], "source_document": "verified.pdf", "source_page": "12", "answer_key": "B"}))
    save = AsyncMock(return_value=({"is_correct": True}, True))
    monkeypatch.setattr(main, "save_attempt", save)
    response = client.post("/v1/questions/00000000-0000-0000-0000-000000000001/answer", headers={"Authorization": "Bearer user-token", "Idempotency-Key": "00000000-0000-4000-8000-000000000001"}, json={"answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == 200
    assert response.json()["saved"] is True and response.json()["answer_key"] == "B"
    assert save.await_args.kwargs["user_id"] == "user-123"
    assert save.await_args.kwargs["is_correct"] is True
    assert "answer_key" not in save.await_args.kwargs


def test_answer_rejects_http_200_with_invalid_verified_answer_key(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"answer_key": "E"}))
    save = AsyncMock()
    monkeypatch.setattr(main, "save_attempt", save)
    response = client.post("/v1/questions/00000000-0000-0000-0000-000000000001/answer", headers={"Authorization": "Bearer user-token", "Idempotency-Key": "00000000-0000-4000-8000-000000000001"}, json={"answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == 502
    save.assert_not_awaited()


def test_answer_returns_404_for_unpublished_or_unverified_question(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value=None))
    save = AsyncMock()
    monkeypatch.setattr(main, "save_attempt", save)
    response = client.post("/v1/questions/00000000-0000-0000-0000-000000000001/answer", headers={"Authorization": "Bearer user-token", "Idempotency-Key": "00000000-0000-4000-8000-000000000001"}, json={"answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == 404
    save.assert_not_awaited()


def test_ai_provider_success_is_instrumented(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only-key")
    monkeypatch.setenv("METRICS_BEARER_TOKEN", "test-scraper-token")

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "A concise verified hint."}}]}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None, headers=None):
            assert url == main.PROVIDERS["groq"][1]
            assert headers["Authorization"] == "Bearer test-only-key"
            return FakeResponse()

    monkeypatch.setattr(main.httpx, "AsyncClient", FakeAsyncClient)
    result = asyncio.run(main.provider_completion("groq", "system", "user"))
    assert result == "A concise verified hint."
    metrics_response = client.get("/metrics", headers={"Authorization": "Bearer test-scraper-token"})
    assert metrics_response.status_code == 200
    metrics = metrics_response.text
    assert "tayar_ai_provider_requests_total" in metrics
    assert 'provider="groq"' in metrics
    assert 'outcome="success"' in metrics
    assert "tayar_ai_provider_request_duration_seconds" in metrics


def test_ai_provider_rejects_malformed_success_payloads(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only-key")
    invalid_payloads = [
        [],
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {"content": "   "}}]},
        {"choices": [{"message": None}]},
    ]

    for payload in invalid_payloads:
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return payload

        class FakeAsyncClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, *args, **kwargs):
                return FakeResponse()

        monkeypatch.setattr(main.httpx, "AsyncClient", FakeAsyncClient)
        try:
            asyncio.run(main.provider_completion("groq", "system", "user"))
        except RuntimeError:
            continue
        raise AssertionError(f"Malformed provider payload was accepted: {payload!r}")


def test_readiness_reports_connected_supabase_without_leaking_secrets(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-ai-key")
    monkeypatch.setattr(firestore_backend, "get_published_questions", AsyncMock(return_value=[{"id": "q1", "exam_id": "rrb_ntpc", "topic_id": "algebra", "topic_name": "Algebra", "question_text": "Question?", "options": ["1", "2", "3", "4"], "source_document": "verified.pdf", "source_page": "12", "answer_key": "B"}]))
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["dependencies"]["firestore"] == "connected"
    assert response.json()["dependencies"]["ai_provider_configured"] is True
    assert "test-ai-key" not in response.text


def test_readiness_rejects_missing_exam_even_when_database_returns_200(monkeypatch):
    monkeypatch.setattr(firestore_backend, "get_published_questions", AsyncMock(return_value=[{"id": "q1", "exam_id": "wrong"}]))
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"]["question_bank"] == "invalid_response"


def test_readiness_requires_a_published_verified_question(monkeypatch):
    monkeypatch.setattr(firestore_backend, "get_published_questions", AsyncMock(return_value=[]))
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"]["question_bank"] == "empty"


def test_readiness_fails_closed_when_supabase_is_unreachable(monkeypatch):
    monkeypatch.setattr(firestore_backend, "get_published_questions", AsyncMock(side_effect=RuntimeError("private")))
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"]["firestore"] == "unavailable"
    assert "private" not in response.text


def test_question_strategy_uses_weak_topic_only_when_a_full_set_exists():
    weakest = {"slug": "algebra", "topic": "Algebra", "attempts": 3, "accuracy_pct": 33.3}
    assert main.choose_question_strategy(weakest, 10, 10) == (
        "weak_topic_focus", "sufficient_verified_topic_coverage"
    )
    assert main.choose_question_strategy(weakest, 9, 10) == (
        "mixed_baseline", "insufficient_verified_questions_for_full_set"
    )
    assert main.choose_question_strategy(None, 20, 10) == (
        "baseline", "baseline_not_established"
    )


def test_question_list_adapts_to_weak_topic_without_exposing_answer_key(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    question = {"id": "q1", "exam_id": "rrb_ntpc", "topic_id": "algebra", "topic_name": "Algebra", "question_text": "Question?", "options": ["1", "2", "3", "4"], "source_document": "verified.pdf", "source_page": "12", "answer_key": "B"}
    get = AsyncMock(return_value=[question])
    monkeypatch.setattr(main, "get_published_questions", get)
    monkeypatch.setattr(main, "count_published_questions", AsyncMock(return_value=12))
    monkeypatch.setattr(main, "list_attempts", AsyncMock(return_value=[{"question_id": f"q{i}", "is_correct": False, "elapsed_ms": 1000} for i in range(3)]))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value=question))
    response = client.get("/v1/questions?limit=10", headers={"Authorization": "Bearer token"})
    assert response.status_code == 200
    assert response.json()["strategy"] == "weak_topic_focus"
    assert get.await_args.kwargs["topic_id"] == "algebra"
    assert "answer_key" not in response.text


def test_attempt_summary_filters_history_to_selected_exam(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "list_attempts", AsyncMock(return_value=[{"question_id": "q1", "is_correct": True, "elapsed_ms": 1000}]))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"exam_id": "other"}))
    response = client.get("/v1/attempts/summary", headers={"Authorization": "Bearer token"})
    assert response.status_code == 200
    assert response.json()["total_attempts"] == 0


def test_attempt_history_requires_bearer_token():
    response = client.get("/v1/attempts/history")
    assert response.status_code == 401


def test_attempt_history_is_paginated_and_does_not_expose_answer_key(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    read = AsyncMock(return_value=[{"question_id": "q1", "is_correct": False, "elapsed_ms": 1000, "answer_given": "A", "created_at": "2026-01-01T00:00:00Z"}])
    monkeypatch.setattr(main, "list_attempts", read)
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"id": "q1", "exam_id": "rrb_ntpc", "topic_id": "algebra", "topic_name": "Algebra", "question_text": "Question?", "options": ["1", "2", "3", "4"], "source_document": "verified.pdf", "source_page": "12", "answer_key": "B"}))
    response = client.get("/v1/attempts/history?limit=5&offset=10", headers={"Authorization": "Bearer token"})
    assert response.status_code == 200
    read.assert_awaited_once_with(user_id="user-123", limit=5, offset=10)
    assert "answer_key" not in response.text


def test_hint_lock_registry_is_strictly_bounded_and_preserves_locked_entries():
    main._hint_locks.clear()

    async def exercise():
        locks = [main._get_hint_lock(f"locked-{index}") for index in range(main.HINT_LOCK_MAX_ENTRIES)]
        assert all(lock is not None for lock in locks)
        for lock in locks:
            await lock.acquire()
        try:
            assert len(main._hint_locks) == main.HINT_LOCK_MAX_ENTRIES
            assert main._get_hint_lock("overflow") is None
        finally:
            for lock in locks:
                lock.release()

    asyncio.run(exercise())
    assert len(main._hint_locks) <= main.HINT_LOCK_MAX_ENTRIES
    main._hint_locks.clear()


def test_hint_request_registry_is_strictly_bounded():
    main._hint_requests.clear()
    for index in range(main.HINT_RATE_LIMIT_MAX_USERS + 25):
        assert main._consume_hint_request(f"user-{index}") is None
    assert len(main._hint_requests) == main.HINT_RATE_LIMIT_MAX_USERS
    assert "user-0" not in main._hint_requests
    assert f"user-{main.HINT_RATE_LIMIT_MAX_USERS + 24}" in main._hint_requests
    main._hint_requests.clear()


def test_api_security_headers_and_dynamic_no_store_policy():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Frame-Options"] == "DENY"

    secure_response = TestClient(main.app, base_url="https://testserver").get("/health")
    assert secure_response.headers["Strict-Transport-Security"].startswith("max-age=31536000")

    config_response = client.get("/v1/config")
    assert config_response.headers["Cache-Control"].startswith("public, max-age=300")


def test_answer_rejects_idempotency_key_reuse_for_different_question(monkeypatch):
    monkeypatch.setattr(main, "resolve_app_user_id", AsyncMock(return_value="user-123"))
    monkeypatch.setattr(main, "get_question", AsyncMock(return_value={"answer_key": "B"}))
    monkeypatch.setattr(main, "save_attempt", AsyncMock(side_effect=ValueError("conflict")))
    response = client.post("/v1/questions/00000000-0000-0000-0000-000000000001/answer", headers={"Authorization": "Bearer user-token", "Idempotency-Key": "00000000-0000-4000-8000-000000000001"}, json={"answer_given": "B", "elapsed_ms": 1000})
    assert response.status_code == 409
    assert "different answer" in response.json()["detail"]


def test_ai_provider_queue_is_bounded_and_fails_fast_when_full(monkeypatch):
    monkeypatch.setattr(main, "AI_PROVIDER_QUEUE_TIMEOUT_SECONDS", 0.001)
    semaphore = asyncio.Semaphore(main.AI_PROVIDER_MAX_CONCURRENCY)
    monkeypatch.setattr(main, "_ai_provider_semaphore", semaphore)

    async def exercise():
        assert await main._acquire_ai_provider_slot() is True
        semaphore.release()

        for _ in range(main.AI_PROVIDER_MAX_CONCURRENCY):
            await semaphore.acquire()
        try:
            assert await main._acquire_ai_provider_slot() is False
        finally:
            for _ in range(main.AI_PROVIDER_MAX_CONCURRENCY):
                semaphore.release()

    asyncio.run(exercise())
