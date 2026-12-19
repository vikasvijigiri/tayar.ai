"""Deterministic local fuzz regressions: never contact an external service."""
import asyncio
import base64
import json
import math
import random
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

from app.identity import token_issuer_hint
from app.learner import Learner, rpc
from app.resilience import _retry_after_seconds, safe_get


def jwt_payload(raw):
    return "header." + base64.urlsafe_b64encode(raw).decode().rstrip("=") + ".sig"


def test_issuer_hint_handles_deeply_nested_untrusted_json():
    assert token_issuer_hint(jwt_payload(b"[" * 2000 + b"0" + b"]" * 2000)) is None


def test_issuer_hint_rejects_non_base64_characters():
    token = jwt_payload(b'{"iss":"https://example.invalid"}')
    header, payload, signature = token.split(".")
    assert token_issuer_hint(header + "." + payload + "!!!!." + signature) is None


def test_seeded_binary_token_corpus_is_total():
    rng = random.Random(47810)
    for _ in range(1200):
        raw = rng.randbytes(rng.randrange(0, 256))
        result = token_issuer_hint(jwt_payload(raw))
        assert result is None or isinstance(result, str)


@pytest.mark.parametrize("issuer", [None, 0, True, [], {}, ["untrusted"]])
def test_issuer_hint_requires_string(issuer):
    assert token_issuer_hint(jwt_payload(json.dumps({"iss": issuer}).encode())) is None


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "1e9999"])
def test_nonfinite_retry_after_is_ignored(value):
    assert _retry_after_seconds(value) is None


def test_retry_after_seeded_header_corpus_is_bounded_or_absent():
    rng = random.Random(7402)
    for _ in range(1000):
        value = "".join(chr(rng.randrange(32, 127)) for _ in range(rng.randrange(0, 80)))
        parsed = _retry_after_seconds(value)
        assert parsed is None or (math.isfinite(parsed) and parsed >= 0)


@pytest.mark.parametrize("setting", ["base_delay_seconds", "max_delay_seconds", "max_elapsed_seconds"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_retry_budget_is_rejected_before_network(setting, value):
    client = AsyncMock()
    with pytest.raises(ValueError, match="retry delays"):
        asyncio.run(safe_get(client, "https://example.invalid", **{setting: value}))
    client.get.assert_not_awaited()


@pytest.mark.parametrize("payload", [[], "private", {"code": []}, {"code": {}}, {"code": 123}, {"code": None}])
def test_rpc_sanitizes_malformed_upstream_errors(payload):
    client = AsyncMock()
    client.post.return_value = httpx.Response(400, json=payload)
    ctx = Learner("owner", "https://example.invalid", {}, client)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(rpc(ctx, "test_rpc", {"p_user_id": "untrusted"}))
    assert exc.value.status_code == 503
    assert exc.value.detail == "Learner data service is unavailable."
    assert client.post.await_args.kwargs["json"]["p_user_id"] == "owner"


@pytest.mark.parametrize(("code", "expected"), [
    ("PT403", 403), ("P0002", 404), ("23505", 409), ("23514", 409), ("22023", 422)
])
def test_rpc_preserves_documented_error_mapping(code, expected):
    client = AsyncMock()
    client.post.return_value = httpx.Response(400, json={"code": code, "message": "private"})
    ctx = Learner("owner", "https://example.invalid", {}, client)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(rpc(ctx, "test_rpc", {}))
    assert exc.value.status_code == expected
    assert "private" not in exc.value.detail
