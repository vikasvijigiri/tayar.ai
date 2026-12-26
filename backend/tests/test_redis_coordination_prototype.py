"""Dependency-free contract tests for the inert Redis coordination prototype."""

import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from experiments.redis_coordination.adapter import RedisCoordination


def test_prototype_requires_explicit_isolated_namespace():
    client = AsyncMock()
    for value in ("", "tayar:prod:v1", "other", "test:bad space", "test:" + "x" * 128):
        with pytest.raises(ValueError):
            RedisCoordination(client, namespace=value)
    coordinator = RedisCoordination(client, namespace="test:isolated")
    assert coordinator.namespace == "test:isolated"
    assert not client.mock_calls


def test_prototype_cache_protocol_and_payload_bounds():
    async def exercise():
        client = AsyncMock()
        coordinator = RedisCoordination(client, namespace="test:isolated")
        client.get.return_value = json.dumps({"provider": "groq", "hint": "Use a ratio."})
        assert await coordinator.get_hint("raw-learner-question") == {
            "provider": "groq",
            "hint": "Use a ratio.",
        }
        assert "raw-learner-question" not in client.get.await_args.args[0]
        await coordinator.set_hint(
            "raw-learner-question", {"provider": None, "hint": "Use a ratio."}
        )
        assert client.eval.await_args.args[1] == 5
        with pytest.raises(ValueError):
            await coordinator.set_hint("bad", {"provider": None, "hint": ""})
        with pytest.raises(ValueError):
            await coordinator.set_hint("oversize", {"provider": None, "hint": "x" * 9000})
        client.get.return_value = "invalid JSON"
        assert await coordinator.get_hint("invalid-cache") is None
        assert client.eval.await_args.args[-1] == "invalid JSON"

    asyncio.run(exercise())


def test_prototype_lock_owner_and_quota_contracts():
    async def exercise():
        client = AsyncMock()
        coordinator = RedisCoordination(client, namespace="prototype:isolated")
        client.set.return_value = True
        token = await coordinator.acquire_singleflight("cache-key", work_timeout_ms=1000)
        assert token
        assert client.set.await_args.kwargs["nx"] is True
        assert client.set.await_args.kwargs["px"] == 60_000
        client.eval.return_value = 1
        assert await coordinator.release_singleflight("cache-key", token)
        assert client.eval.await_args.args[-1] == token
        client.eval.return_value = 25
        assert await coordinator.consume_hint_request("learner-id", limit=2) == 25
        with pytest.raises(ValueError):
            await coordinator.consume_hint_request("learner-id", limit=0)

    asyncio.run(exercise())
