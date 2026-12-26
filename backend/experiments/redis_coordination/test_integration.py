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
from redis.exceptions import ResponseError  # noqa: E402


def test_distributed_hint_cache_and_payload_validation():
    async def exercise():
        client = Redis.from_url(_redis_url(), decode_responses=True)
        coordinator = RedisCoordination(client, namespace=f"test:{uuid4()}")
        try:
            assert await coordinator.get_hint("question-v1") is None
            await coordinator.set_hint(
                "question-v1", {"provider": "groq", "hint": "Use the ratio."}
            )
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
            token = await first.acquire_singleflight("same-hint", work_timeout_ms=1000)
            assert token
            assert await second.acquire_singleflight("same-hint", work_timeout_ms=1000) is None
            assert not await second.release_singleflight("same-hint", "not-the-owner")
            assert await first.release_singleflight("same-hint", token)
            assert await second.acquire_singleflight("same-hint", work_timeout_ms=1000)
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
            allowed, state, first_permit = await first.allow_provider("groq", work_timeout_ms=1000)
            assert allowed and state == "closed" and first_permit
            allowed, state, second_permit = await second.allow_provider(
                "groq", work_timeout_ms=1000
            )
            assert allowed and state == "closed" and second_permit
            assert (
                await first.record_provider_failure(
                    "groq", permit=first_permit, failure_threshold=2, recovery_seconds=1
                )
                == "closed"
            )
            assert (
                await second.record_provider_failure(
                    "groq", permit=second_permit, failure_threshold=2, recovery_seconds=1
                )
                == "open"
            )
            allowed, state, permit = await first.allow_provider("groq", work_timeout_ms=1000)
            assert not allowed and state == "open" and permit is None
            await asyncio.sleep(1.05)
            allowed, state, probe = await first.allow_provider("groq", work_timeout_ms=1000)
            assert allowed and state == "half_open" and probe
            allowed, state, other_probe = await second.allow_provider("groq", work_timeout_ms=1000)
            assert not allowed and state == "half_open" and other_probe is None
            assert await first.record_provider_success("groq", probe) == "closed"
            allowed, state, permit = await second.allow_provider("groq", work_timeout_ms=1000)
            assert allowed and state == "closed" and permit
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
            token = await first.acquire_ai_slot(limit=1, work_timeout_ms=1000)
            assert token
            assert await second.acquire_ai_slot(limit=1, work_timeout_ms=1000) is None
            await first.release_ai_slot(token)
            assert await second.acquire_ai_slot(limit=1, work_timeout_ms=1000)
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


def test_expired_probe_cannot_close_breaker_owned_by_new_probe():
    async def exercise():
        namespace = f"test:{uuid4()}"
        first = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True), namespace=namespace
        )
        second = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True), namespace=namespace
        )
        try:
            _, _, permit = await first.allow_provider("groq", work_timeout_ms=1000)
            await first.record_provider_failure(
                "groq", permit=permit, failure_threshold=1, recovery_seconds=1
            )
            await asyncio.sleep(1.05)
            allowed, _, old = await first.allow_provider("groq", work_timeout_ms=1000)
            assert allowed and old
            _, probe_key = first._provider_keys("groq")
            await first.client.pexpire(probe_key, 1)
            await asyncio.sleep(0.02)
            allowed, _, current = await second.allow_provider("groq", work_timeout_ms=1000)
            assert allowed and current and current != old
            assert await first.record_provider_success("groq", old) == "half_open"
            assert (
                await first.record_provider_failure(
                    "groq", permit=old, failure_threshold=1, recovery_seconds=1
                )
                == "half_open"
            )
            await first.release_provider_permit("groq", old)
            assert await first.client.get(probe_key) == current
            allowed, state, _ = await first.allow_provider("groq", work_timeout_ms=1000)
            assert (allowed, state) == (False, "half_open")
            assert (
                await second.record_provider_failure(
                    "groq", permit=current, failure_threshold=100, recovery_seconds=1
                )
                == "open"
            )
        finally:
            await first.client.aclose()
            await second.client.aclose()

    asyncio.run(exercise())


def test_closed_permits_are_single_use_and_fenced_across_epochs():
    async def exercise():
        c = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True), namespace=f"test:{uuid4()}"
        )
        try:
            _, _, fired = await c.allow_provider("groq", work_timeout_ms=1000)
            _, _, stale = await c.allow_provider("groq", work_timeout_ms=1000)
            _, _, cancelled = await c.allow_provider("groq", work_timeout_ms=1000)
            await c.release_provider_permit("groq", cancelled)
            assert (
                await c.record_provider_failure(
                    "groq", permit=cancelled, failure_threshold=1, recovery_seconds=1
                )
                == "closed"
            )
            assert (
                await c.record_provider_failure(
                    "groq", permit=fired, failure_threshold=2, recovery_seconds=1
                )
                == "closed"
            )
            assert (
                await c.record_provider_failure(
                    "groq", permit=fired, failure_threshold=2, recovery_seconds=1
                )
                == "closed"
            )
            _, _, fresh = await c.allow_provider("groq", work_timeout_ms=1000)
            assert (
                await c.record_provider_failure(
                    "groq", permit=fresh, failure_threshold=2, recovery_seconds=1
                )
                == "open"
            )
            assert await c.record_provider_success("groq", stale) == "open"
            await asyncio.sleep(1.05)
            _, _, probe = await c.allow_provider("groq", work_timeout_ms=1000)
            assert await c.record_provider_success("groq", probe) == "closed"
            assert (
                await c.record_provider_failure(
                    "groq", permit=stale, failure_threshold=1, recovery_seconds=1
                )
                == "closed"
            )
        finally:
            await c.client.aclose()

    asyncio.run(exercise())


def test_mixed_slot_lease_cannot_expire_longer_running_slot_or_change_limit():
    async def exercise():
        c = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True), namespace=f"test:{uuid4()}"
        )
        try:
            long_slot = await c.acquire_ai_slot(work_timeout_ms=1000, limit=2, lease_ms=60000)
            assert long_slot
            short_slot = await c.acquire_ai_slot(work_timeout_ms=1000, limit=2, lease_ms=5000)
            assert short_slot
            assert await c.client.pttl(f"{c.namespace}:ai-provider-slots") > 50000
            with pytest.raises(ResponseError, match="inconsistent AI slot limit"):
                await c.acquire_ai_slot(work_timeout_ms=1000, limit=3)
            with pytest.raises(ValueError, match="bounded work timeout"):
                await c.acquire_ai_slot(work_timeout_ms=5000, limit=2, lease_ms=5000)
            await c.release_ai_slot(short_slot)
            assert await c.acquire_ai_slot(work_timeout_ms=1000, limit=2)
        finally:
            await c.client.aclose()

    asyncio.run(exercise())


def test_cache_policy_mismatch_is_rejected_without_mutation():
    async def exercise():
        namespace = f"test:{uuid4()}"
        client = Redis.from_url(_redis_url(), decode_responses=True)
        c = RedisCoordination(client, namespace=namespace, hint_cache_ttl_seconds=30)
        inconsistent = RedisCoordination(client, namespace=namespace, hint_cache_ttl_seconds=60)
        try:
            await c.set_hint("key", {"hint": "Original", "provider": None})
            with pytest.raises(ResponseError, match="inconsistent hint cache policy"):
                await inconsistent.set_hint("key", {"hint": "Changed", "provider": None})
            assert await c.get_hint("key") == {"hint": "Original", "provider": None}
        finally:
            await client.aclose()

    asyncio.run(exercise())


def test_redis_acl_denies_cross_namespace_access_and_failure_propagates():
    async def exercise():
        from redis.exceptions import RedisError

        admin = Redis.from_url(_redis_url(), decode_responses=True)
        namespace = f"test:{uuid4()}"
        username = f"test-{uuid4()}"
        password = uuid4().hex
        client = None
        try:
            await admin.execute_command(
                "ACL",
                "SETUSER",
                username,
                "reset",
                "on",
                f">{password}",
                f"~{namespace}:*",
                "+@read",
                "+@write",
                "+eval",
                "+time",
                "+ping",
                "+select",
                "+hello",
                "+client|setinfo",
            )
            client = Redis.from_url(
                _redis_url(), username=username, password=password, decode_responses=True
            )
            c = RedisCoordination(client, namespace=namespace)
            assert await c.acquire_singleflight("hint", work_timeout_ms=1000)
            with pytest.raises(RedisError):
                await RedisCoordination(client, namespace=f"test:{uuid4()}").get_hint("hint")
            # Revoking the disposable account proves fail-closed rather than a silent local fallback.
            await admin.execute_command("ACL", "DELUSER", username)
            with pytest.raises(RedisError):
                await c.acquire_ai_slot(work_timeout_ms=1000)
        finally:
            if client:
                await client.aclose()
            await admin.execute_command("ACL", "DELUSER", username)
            await admin.aclose()

    asyncio.run(exercise())


def test_independent_processes_share_quota_and_singleflight():
    import json
    import subprocess
    import sys

    namespace = f"test:{uuid4()}"
    code = """
import asyncio, json, os, sys
from redis.asyncio import Redis
from experiments.redis_coordination.adapter import RedisCoordination
async def work():
    c = RedisCoordination(Redis.from_url(os.environ["TEST_REDIS_URL"]), namespace=sys.argv[1])
    try:
        lock = await c.acquire_singleflight("shared", work_timeout_ms=1000)
        slot = await c.acquire_ai_slot(limit=1, work_timeout_ms=1000)
        quota = await c.consume_hint_request("learner", limit=1)
        print(json.dumps({"lock": bool(lock), "slot": bool(slot), "quota": quota is None}))
    finally:
        await c.client.aclose()
asyncio.run(work())
"""
    children = [
        subprocess.Popen(
            [sys.executable, "-c", code, namespace], stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        for _ in range(2)
    ]
    try:
        results = []
        for child in children:
            out, err = child.communicate(timeout=15)
            assert child.returncode == 0, err.decode()
            results.append(json.loads(out))
        for key in ("lock", "slot", "quota"):
            assert sum(result[key] for result in results) == 1
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.wait()


def test_expired_closed_permit_and_timeout_budget():
    async def exercise():
        c = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True), namespace=f"test:{uuid4()}"
        )
        try:
            _, _, permit = await c.allow_provider("groq", work_timeout_ms=1000)
            await c.client.pexpire(c._permit_key("groq", permit), 1)
            await asyncio.sleep(0.02)
            assert (
                await c.record_provider_failure(
                    "groq", permit=permit, failure_threshold=1, recovery_seconds=1
                )
                == "closed"
            )
            with pytest.raises(ValueError, match="bounded work timeout"):
                await c.allow_provider("groq", work_timeout_ms=30000)
            with pytest.raises(ValueError, match="bounded work timeout"):
                await c.acquire_singleflight("some-key", work_timeout_ms=60000)
        finally:
            await c.client.aclose()

    asyncio.run(exercise())


def test_cache_ttl_and_expiry_are_shared_between_clients():
    async def exercise():
        namespace = f"test:{uuid4()}"
        first = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True),
            namespace=namespace,
            hint_cache_ttl_seconds=1,
            hint_cache_max_entries=1,
        )
        second = RedisCoordination(
            Redis.from_url(_redis_url(), decode_responses=True),
            namespace=namespace,
            hint_cache_ttl_seconds=1,
            hint_cache_max_entries=1,
        )
        try:
            await first.set_hint("one", {"hint": "one", "provider": None})
            assert await second.get_hint("one") == {"hint": "one", "provider": None}
            await asyncio.sleep(1.05)
            assert await second.get_hint("one") is None
            await second.set_hint("two", {"hint": "two", "provider": "groq"})
            assert await first.get_hint("two") == {"hint": "two", "provider": "groq"}
            assert await first.client.zcard(f"{namespace}:hint-cache-index") == 1
        finally:
            await first.client.aclose()
            await second.client.aclose()

    asyncio.run(exercise())
