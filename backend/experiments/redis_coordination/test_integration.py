import asyncio
import os
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from experiments.redis_coordination.adapter import RedisCoordination

def _redis_url():
    value = os.getenv("TEST_REDIS_URL")
    if not value:
        pytest.skip("TEST_REDIS_URL is not configured.")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "redis"
        or parsed.hostname not in {"127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path != "/15"
        or parsed.port is None
    ):
        pytest.fail("Real Redis tests require a disposable loopback Redis server on database 15.")
    return value


if not os.getenv("TEST_REDIS_URL"):
    pytest.skip("Real Redis integration is explicitly opt-in.", allow_module_level=True)

# An explicitly requested integration run must fail if its pinned client is missing.
from redis.asyncio import Redis  # noqa: E402


def test_distributed_hint_cache_and_payload_validation():
    async def exercise():
        client = Redis.from_url(_redis_url(), decode_responses=True)
        coordinator = RedisCoordination(client, namespace=f"test:{uuid4()}")
        try:
            assert await coordinator.get_hint("question-v1") is None
            await coordinator.set_hint("question-v1", {"provider": "groq", "hint": "Use the ratio."})
            assert await coordinator.get_hint("question-v1") == {
                "provider": "groq",
                "hint": "Use the ratio.",
            }
            with pytest.raises(ValueError):
                await coordinator.set_hint("bad", {"provider": "groq", "hint": ""})
        finally:
            await client.aclose()

    asyncio.run(exercise())


def test_distributed_sliding_window_quota_is_shared_across_clients():
    async def exercise():
        url = _redis_url()
        namespace = f"test:{uuid4()}"
        first = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        second = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        try:
            assert await first.consume_hint_request("user-1", limit=2, window_seconds=60) is None
            assert await second.consume_hint_request("user-1", limit=2, window_seconds=60) is None
            retry_after = await first.consume_hint_request("user-1", limit=2, window_seconds=60)
            assert retry_after is not None and 1 <= retry_after <= 60
        finally:
            await first.client.aclose()
            await second.client.aclose()

    asyncio.run(exercise())


def test_distributed_singleflight_lock_requires_owner_token():
    async def exercise():
        url = _redis_url()
        namespace = f"test:{uuid4()}"
        first = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        second = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        try:
            token = await first.acquire_singleflight("same-hint")
            assert token
            assert await second.acquire_singleflight("same-hint") is None
            assert not await second.release_singleflight("same-hint", "not-the-owner")
            assert await first.release_singleflight("same-hint", token)
            assert await second.acquire_singleflight("same-hint")
        finally:
            await first.client.aclose()
            await second.client.aclose()

    asyncio.run(exercise())


def test_distributed_provider_breaker_shares_open_and_half_open_state():
    async def exercise():
        url = _redis_url()
        namespace = f"test:{uuid4()}"
        first = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        second = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        try:
            allowed, state, probe = await first.allow_provider(
                "groq", probe_token="probe-a", recovery_seconds=1
            )
            assert allowed and state == "closed" and probe is None
            assert await first.record_provider_failure(
                "groq", failure_threshold=2, recovery_seconds=1
            ) == "closed"
            assert await second.record_provider_failure(
                "groq", failure_threshold=2, recovery_seconds=1
            ) == "open"
            allowed, state, probe = await first.allow_provider(
                "groq", probe_token="probe-b", recovery_seconds=1
            )
            assert not allowed and state == "open" and probe is None
            await asyncio.sleep(1.05)
            allowed, state, probe = await first.allow_provider(
                "groq", probe_token="probe-c", recovery_seconds=1
            )
            assert allowed and state == "half_open" and probe == "probe-c"
            allowed, state, other_probe = await second.allow_provider(
                "groq", probe_token="probe-d", recovery_seconds=1
            )
            assert not allowed and state == "half_open" and other_probe is None
            await first.record_provider_success("groq", probe)
            allowed, state, probe = await second.allow_provider(
                "groq", probe_token="probe-e", recovery_seconds=1
            )
            assert allowed and state == "closed" and probe is None
        finally:
            await first.client.aclose()
            await second.client.aclose()

    asyncio.run(exercise())


def test_distributed_ai_concurrency_limit_is_shared_across_clients():
    async def exercise():
        url = _redis_url()
        namespace = f"test:{uuid4()}"
        first = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        second = RedisCoordination(Redis.from_url(url, decode_responses=True), namespace=namespace)
        try:
            token = await first.acquire_ai_slot(limit=1)
            assert token
            assert await second.acquire_ai_slot(limit=1) is None
            await first.release_ai_slot(token)
            assert await second.acquire_ai_slot(limit=1)
        finally:
            await first.client.aclose()
            await second.client.aclose()

    asyncio.run(exercise())


def test_distributed_hint_cache_evicts_oldest_entry_at_capacity():
    async def exercise():
        client = Redis.from_url(_redis_url(), decode_responses=True)
        coordinator = RedisCoordination(
            client,
            namespace=f"test:{uuid4()}",
            hint_cache_max_entries=2,
        )
        try:
            await coordinator.set_hint("first", {"provider": "groq", "hint": "First hint."})
            await coordinator.set_hint("second", {"provider": "groq", "hint": "Second hint."})
            await coordinator.set_hint("third", {"provider": "groq", "hint": "Third hint."})
            assert await coordinator.get_hint("first") is None
            assert await coordinator.get_hint("second") == {
                "provider": "groq",
                "hint": "Second hint.",
            }
            assert await coordinator.get_hint("third") == {
                "provider": "groq",
                "hint": "Third hint.",
            }
        finally:
            await client.aclose()

    asyncio.run(exercise())


def test_distributed_hint_cache_overwrite_keeps_one_index_entry():
    async def exercise():
        client = Redis.from_url(_redis_url(), decode_responses=True)
        namespace = f"test:{uuid4()}"
        coordinator = RedisCoordination(
            client,
            namespace=namespace,
            hint_cache_max_entries=2,
        )
        try:
            await coordinator.set_hint("first", {"provider": "groq", "hint": "Old first."})
            await coordinator.set_hint("second", {"provider": "groq", "hint": "Second."})
            await coordinator.set_hint("first", {"provider": "groq", "hint": "Updated first."})
            await coordinator.set_hint("third", {"provider": "groq", "hint": "Third."})
            assert await coordinator.get_hint("first") == {
                "provider": "groq",
                "hint": "Updated first.",
            }
            assert await coordinator.get_hint("second") is None
            assert await coordinator.get_hint("third") == {
                "provider": "groq",
                "hint": "Third.",
            }
            assert await client.zcard(f"{namespace}:hint-cache-index") == 2
        finally:
            await client.aclose()

    asyncio.run(exercise())
