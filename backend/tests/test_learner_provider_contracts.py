"""Exercise the real learner HTTP boundary using an isolated legacy transport."""
import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import learner, main

OWNER = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
SESSION = "33333333-3333-4333-8333-333333333333"
Q1 = "44444444-4444-4444-8444-444444444444"
Q2 = "55555555-5555-4555-8555-555555555555"


@pytest.fixture
def legacy_client(monkeypatch):
    monkeypatch.setenv("LEARNER_SERVICES_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_URL", "https://db.example/")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "fixture-anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fixture-service")
    monkeypatch.setattr(learner, "firestore_enabled", lambda: False)
    requests = []
    replies = []

    def dispatch(request):
        requests.append(request)
        assert request.headers["apikey"] == "fixture-service"
        assert request.headers["authorization"] == "Bearer fixture-service"
        assert replies, f"Unexpected upstream request: {request.url}"
        return replies.pop(0)

    @asynccontextmanager
    async def pooled_client(timeout):
        assert timeout == 12.0
        async with httpx.AsyncClient(transport=httpx.MockTransport(dispatch)) as client:
            yield client

    resolver = AsyncMock(return_value=OWNER)
    monkeypatch.setattr(learner, "resolve_app_user_id", resolver)
    monkeypatch.setattr(main, "pooled_http_client", pooled_client)
    app = FastAPI()
    app.include_router(learner.router)
    with TestClient(app) as client:
        client.headers.update({"Authorization": "Bearer fixture-learner", "Idempotency-Key": SESSION})
        yield client, requests, replies, resolver
    assert not replies, "Expected upstream responses were not consumed"


def test_legacy_create_session_uses_verified_identity(legacy_client):
    client, requests, replies, resolver = legacy_client
    replies.append(httpx.Response(200, json={"id": SESSION}))
    assert client.post("/v1/practice-sessions", json={"count": 4, "mode": "revision"}).json() == {"id": SESSION}
    assert len(requests) == 1
    assert requests[0].url.path == "/rest/v1/rpc/create_practice_session"
    assert json.loads(requests[0].content) == {
        "p_user_id": OWNER, "p_session_id": SESSION, "p_count": 4,
        "p_mode": "revision", "p_exam_id": "rrb_ntpc",
    }
    assert resolver.await_args.args[1:] == (
        "fixture-learner", "https://db.example", "fixture-anon", "fixture-service",
    )


@pytest.mark.parametrize(("code", "expected"), [
    ("PT403", 403), ("P0002", 404), ("23505", 409), ("23514", 409),
    ("22023", 422), ("private-code", 503), (["bad"], 503),
])
def test_legacy_rpc_errors_do_not_leak_provider_data(legacy_client, code, expected):
    client, requests, replies, _ = legacy_client
    replies.append(httpx.Response(400, json={"code": code, "message": "private database detail"}))
    response = client.post(
        f"/v1/practice-sessions/{SESSION}/answers",
        json={"question_id": Q1, "answer_given": "B", "elapsed_ms": 250},
    )
    assert response.status_code == expected
    assert "private" not in response.text
    assert json.loads(requests[0].content) == {
        "p_user_id": OWNER, "p_session_id": SESSION, "p_question_id": Q1,
        "p_key": SESSION, "p_answer": "B", "p_elapsed": 250,
    }


@pytest.mark.parametrize(("upstream_status", "expected"), [(400, 503), (200, 502)])
def test_invalid_rpc_json_is_rejected(legacy_client, upstream_status, expected):
    client, _, replies, _ = legacy_client
    replies.append(httpx.Response(upstream_status, text="private malformed JSON"))
    response = client.get("/v1/revision/due")
    assert response.status_code == expected
    assert "private" not in response.text


@pytest.mark.parametrize("reply", [
    httpx.Response(200, text="private malformed JSON"),
    httpx.Response(200, json={"secret": "private"}),
    httpx.Response(200, json=["private"]),
])
def test_invalid_legacy_records_are_rejected(legacy_client, reply):
    client, _, replies, _ = legacy_client
    replies.append(reply)
    response = client.get("/v1/practice-sessions")
    assert response.status_code == 502
    assert "private" not in response.text


def test_list_sessions_is_scoped_to_authenticated_learner(legacy_client):
    client, requests, replies, _ = legacy_client
    replies.append(httpx.Response(200, json=[{"id": SESSION}]))
    response = client.get(f"/v1/practice-sessions?limit=3&user_id={OTHER}")
    assert response.json() == {"sessions": [{"id": SESSION}]}
    assert requests[0].url.path == "/rest/v1/practice_sessions"
    assert requests[0].url.params["user_id"] == f"eq.{OWNER}"
    assert requests[0].url.params["limit"] == "3"


@pytest.mark.parametrize("session_rows", [[], [{}], [{"question_ids": []}], [{"question_ids": ["invalid"]}]])
def test_session_rejects_missing_or_invalid_question_ids_before_lookup(legacy_client, session_rows):
    client, requests, replies, _ = legacy_client
    replies.append(httpx.Response(200, json=session_rows))
    response = client.get(f"/v1/practice-sessions/{SESSION}")
    assert response.status_code == (404 if not session_rows else 502)
    assert len(requests) == 1
    assert requests[0].url.params["user_id"] == f"eq.{OWNER}"


def test_session_restores_order_and_allowlists_all_provider_records(legacy_client):
    client, requests, replies, _ = legacy_client
    replies.extend([
        httpx.Response(200, json=[{
            "id": SESSION, "question_ids": [Q2, Q1], "secret": "private-session",
        }]),
        httpx.Response(200, json=[
            {"id": Q1, "question_text": "First", "answer_key": "private-answer"},
            {"id": Q2, "question_text": "Second", "solution_steps": ["private-solution"]},
            {"id": OTHER, "question_text": "private-unrequested"},
        ]),
        httpx.Response(200, json=[{
            "question_id": Q1, "attempts": {
                "id": "attempt", "answer_given": "A", "is_correct": True,
                "elapsed_ms": 99, "user_id": OWNER, "secret": "private-attempt",
            },
        }]),
    ])
    response = client.get(f"/v1/practice-sessions/{SESSION}?user_id={OTHER}")
    assert response.status_code == 200
    body = response.json()
    assert [q["id"] for q in body["questions"]] == [Q2, Q1]
    assert body["unavailable_question_count"] == 0
    assert body["answers"] == [{"question_id": Q1, "id": "attempt", "answer_given": "A",
                                "is_correct": True, "elapsed_ms": 99}]
    assert "private-" not in response.text
    assert requests[0].url.params["user_id"] == f"eq.{OWNER}"
    assert requests[1].url.params["active"] == "eq.true"
    assert requests[1].url.params["source_verified"] == "eq.true"
    assert requests[2].url.params["attempts.user_id"] == f"eq.{OWNER}"


def test_session_reports_missing_verified_question_without_substituting(legacy_client):
    client, _, replies, _ = legacy_client
    replies.extend([
        httpx.Response(200, json=[{"id": SESSION, "question_ids": [Q1, Q2]}]),
        httpx.Response(200, json=[{"id": Q1, "question_text": "Verified"}]),
        httpx.Response(200, json=[]),
    ])
    body = client.get(f"/v1/practice-sessions/{SESSION}").json()
    assert body["unavailable_question_count"] == 1
    assert [q["id"] for q in body["questions"]] == [Q1]


def test_revision_rpc_preserves_limit_and_owner(legacy_client):
    client, requests, replies, _ = legacy_client
    items = [{"question_id": Q1, "question_text": "Review"}]
    replies.append(httpx.Response(200, json=items))
    body = client.get("/v1/revision/due?limit=5").json()
    assert body["items"] == items
    assert "24 hours" in body["schedule"]
    assert requests[0].url.path == "/rest/v1/rpc/due_revision"
    assert json.loads(requests[0].content) == {"p_user_id": OWNER, "p_limit": 5}


@pytest.mark.parametrize("dataset", ["attempts", "practice_sessions"])
@pytest.mark.parametrize("has_next", [True, False])
def test_legacy_export_is_owner_scoped_and_uses_lookahead_pagination(legacy_client, dataset, has_next):
    client, requests, replies, _ = legacy_client
    records = [{"id": "a", "secret": "private"}]
    if has_next:
        records.append({"id": "b"})
    replies.append(httpx.Response(200, json=records))
    response = client.get(f"/v1/me/export?dataset={dataset}&limit=1&offset=7&user_id={OTHER}")
    assert response.status_code == 200
    body = response.json()
    assert body["learner_id"] == OWNER
    assert body["dataset"] == dataset
    assert [r["id"] for r in body["records"]] == ["a"]
    assert body["next_offset"] == (8 if has_next else None)
    assert "secret" not in response.text
    assert requests[0].url.path == f"/rest/v1/{dataset}"
    assert requests[0].url.params["limit"] == "2"
    assert requests[0].url.params["offset"] == "7"
    assert requests[0].url.params["user_id"] == f"eq.{OWNER}"


def test_unconfigured_legacy_provider_rejects_request_before_network(legacy_client, monkeypatch):
    client, requests, _, resolver = legacy_client
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY")
    response = client.get("/v1/practice-sessions")
    assert response.status_code == 503
    assert requests == []
    resolver.assert_not_awaited()


def test_authentication_transport_failure_is_sanitized(legacy_client):
    client, requests, _, resolver = legacy_client
    resolver.side_effect = httpx.ConnectError("private transport error")
    response = client.get("/v1/practice-sessions")
    assert response.status_code == 503
    assert "private" not in response.text
    assert requests == []
