"""Isolated Redis coordination prototype; never imported by production runtime.

Durable Firestore idempotency and answer persistence remain authoritative.
Requires an explicitly injected client and isolated namespace; no connection is opened here.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from typing import Any

_COMPARE_AND_DELETE = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""

_STORE_HINT = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local ttl_ms = tonumber(ARGV[2]) * 1000
local policy = ARGV[2] .. ':' .. ARGV[3]
local configured = redis.call('GET', KEYS[5])
if configured and configured ~= policy then
  return redis.error_reply('ERR inconsistent hint cache policy')
end
redis.call('SET', KEYS[5], policy, 'PX', ttl_ms * 2)
local previous = redis.call('HGET', KEYS[4], KEYS[1])
if previous then
  redis.call('ZREM', KEYS[2], previous)
end
local sequence = redis.call('INCR', KEYS[3])
local member = string.format('%020d|%s', sequence, KEYS[1])
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])
redis.call('ZADD', KEYS[2], now, member)
redis.call('HSET', KEYS[4], KEYS[1], member)
local expired = redis.call('ZRANGEBYSCORE', KEYS[2], '-inf', now - ttl_ms)
for _, old_member in ipairs(expired) do
  local separator = string.find(old_member, '|', 1, true)
  local old_key = string.sub(old_member, separator + 1)
  if redis.call('HGET', KEYS[4], old_key) == old_member then
    redis.call('HDEL', KEYS[4], old_key)
  end
  redis.call('ZREM', KEYS[2], old_member)
end
local count = redis.call('ZCARD', KEYS[2])
local excess = count - tonumber(ARGV[3])
if excess > 0 then
  local victims = redis.call('ZRANGE', KEYS[2], 0, excess - 1)
  for _, victim in ipairs(victims) do
    local separator = string.find(victim, '|', 1, true)
    local victim_key = string.sub(victim, separator + 1)
    redis.call('ZREM', KEYS[2], victim)
    if redis.call('HGET', KEYS[4], victim_key) == victim then
      redis.call('DEL', victim_key)
      redis.call('HDEL', KEYS[4], victim_key)
    end
  end
end
redis.call('PEXPIRE', KEYS[2], ttl_ms * 2)
redis.call('PEXPIRE', KEYS[3], ttl_ms * 2)
redis.call('PEXPIRE', KEYS[4], ttl_ms * 2)
return 1
"""

_CONSUME_WINDOW = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window_ms)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  if oldest[2] then
    return math.max(1, math.ceil((tonumber(oldest[2]) + window_ms - now) / 1000))
  end
  return 1
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window_ms)
return 0
"""

# All state transitions are atomic. A closed permit records its epoch; a
# half-open permit is the unique probe owner. Every completion consumes it.
_ALLOW_PROVIDER = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local open_until = tonumber(redis.call('HGET', KEYS[1], 'open_until_ms') or '0')
if open_until > now then
  return {0, 'open'}
end
if open_until > 0 then
  local acquired = redis.call('SET', KEYS[2], ARGV[1], 'NX', 'PX', ARGV[2])
  if acquired then
    redis.call('PEXPIRE', KEYS[1], 86400000)
    return {1, 'half_open'}
  end
  return {0, 'half_open'}
end
local epoch = redis.call('HGET', KEYS[1], 'epoch')
if not epoch then
  epoch = ARGV[1]
  redis.call('HSET', KEYS[1], 'epoch', epoch)
end
redis.call('SET', KEYS[3], epoch, 'PX', ARGV[2])
redis.call('PEXPIRE', KEYS[1], 86400000)
return {1, 'closed'}
"""

_COMPLETE_PROVIDER = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local open_until = tonumber(redis.call('HGET', KEYS[1], 'open_until_ms') or '0')
local state = 'closed'
if open_until > now then
  state = 'open'
elseif open_until > 0 then
  state = 'half_open'
end
if state == 'half_open' then
  if redis.call('GET', KEYS[2]) ~= ARGV[1] then
    return state
  end
  redis.call('DEL', KEYS[2])
elseif state == 'closed' then
  local epoch = redis.call('HGET', KEYS[1], 'epoch')
  local permit_epoch = redis.call('GET', KEYS[3])
  if not epoch or permit_epoch ~= epoch then
    return state
  end
  redis.call('DEL', KEYS[3])
else
  return state
end
if ARGV[2] == 'success' then
  if state == 'half_open' then
    redis.call('HDEL', KEYS[1], 'open_until_ms')
    redis.call('HSET', KEYS[1], 'epoch', ARGV[1])
  end
  redis.call('HSET', KEYS[1], 'failures', 0)
  redis.call('PEXPIRE', KEYS[1], 86400000)
  return 'closed'
end
local failures = redis.call('HINCRBY', KEYS[1], 'failures', 1)
if state == 'half_open' or failures >= tonumber(ARGV[3]) then
  redis.call('HSET', KEYS[1], 'open_until_ms', now + tonumber(ARGV[4]))
  redis.call('HDEL', KEYS[1], 'epoch')
  state = 'open'
end
redis.call('PEXPIRE', KEYS[1], 86400000)
return state
"""

_RELEASE_PROVIDER = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  redis.call('DEL', KEYS[1])
end
return redis.call('DEL', KEYS[2])
"""


_ACQUIRE_AI_SLOT = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
local count = redis.call('ZCARD', KEYS[1])
local policy = redis.call('GET', KEYS[2])
if count > 0 and policy ~= ARGV[1] then
  return redis.error_reply('ERR inconsistent AI slot limit')
end
if count >= tonumber(ARGV[1]) then
  return 0
end
redis.call('ZADD', KEYS[1], now + tonumber(ARGV[2]), ARGV[3])
local highest = redis.call('ZREVRANGE', KEYS[1], 0, 0, 'WITHSCORES')
local ttl = math.max(1, tonumber(highest[2]) - now)
redis.call('PEXPIRE', KEYS[1], ttl)
redis.call('SET', KEYS[2], ARGV[1], 'PX', ttl)
return 1
"""


class RedisCoordination:
    """Bounded, namespaced Redis primitives for cache, quota, locks and breakers."""

    def __init__(
        self,
        client: Any,
        *,
        namespace: str,
        publish_breaker: Callable[[str, str], None] | None = None,
        hint_cache_ttl_seconds: int = 3600,
        singleflight_lease_ms: int = 60_000,
        half_open_lease_ms: int = 30_000,
        hint_cache_max_entries: int = 5_000,
    ) -> None:
        normalized_namespace = namespace.strip(":")
        if (
            not normalized_namespace.startswith(("test:", "prototype:"))
            or len(normalized_namespace) > 128
            or any(
                not (character.isalnum() or character in ":-_.")
                for character in normalized_namespace
            )
        ):
            raise ValueError(
                "Redis namespace must be an isolated test: or prototype: bounded identifier."
            )
        self.client = client
        self.namespace = normalized_namespace
        self.publish_breaker = publish_breaker
        self.hint_cache_ttl_seconds = max(1, min(hint_cache_ttl_seconds, 3600))
        self.hint_cache_max_entries = max(1, min(hint_cache_max_entries, 50_000))
        self.singleflight_lease_ms = max(5_000, min(singleflight_lease_ms, 120_000))
        self.half_open_lease_ms = max(5_000, min(half_open_lease_ms, 60_000))

    def _key(self, capability: str, value: str) -> str:
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
        return f"{self.namespace}:{capability}:{digest}"

    async def get_hint(self, cache_key: str) -> dict[str, str | None] | None:
        value = await self.client.get(self._key("hint-cache", cache_key))
        if value is None:
            return None
        try:
            result = json.loads(value)
        except (TypeError, ValueError):
            await self.client.eval(
                _COMPARE_AND_DELETE, 1, self._key("hint-cache", cache_key), value
            )
            return None
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("hint"), str)
            or not result.get("hint").strip()
            or (result.get("provider") is not None and not isinstance(result.get("provider"), str))
        ):
            await self.client.eval(
                _COMPARE_AND_DELETE, 1, self._key("hint-cache", cache_key), value
            )
            return None
        return {"hint": result["hint"], "provider": result.get("provider")}

    async def set_hint(self, cache_key: str, result: dict[str, str | None]) -> None:
        if (
            not isinstance(result.get("hint"), str)
            or not result["hint"].strip()
            or (result.get("provider") is not None and not isinstance(result.get("provider"), str))
        ):
            raise ValueError("Only validated hint results may be cached.")
        serialized = json.dumps(
            {"hint": result["hint"], "provider": result.get("provider")},
            separators=(",", ":"),
            ensure_ascii=False,
        )
        if len(serialized.encode("utf-8")) > 8192:
            raise ValueError("Hint cache payload exceeds the configured size limit.")
        await self.client.eval(
            _STORE_HINT,
            5,
            self._key("hint-cache", cache_key),
            f"{self.namespace}:hint-cache-index",
            f"{self.namespace}:hint-cache-sequence",
            f"{self.namespace}:hint-cache-members",
            f"{self.namespace}:hint-cache-policy",
            serialized,
            self.hint_cache_ttl_seconds,
            self.hint_cache_max_entries,
        )

    async def consume_hint_request(
        self, user_id: str, *, limit: int = 10, window_seconds: int = 60
    ) -> int | None:
        if not 1 <= limit <= 100 or not 1 <= window_seconds <= 3600:
            raise ValueError("Rate limit and window must be within their configured bounds.")
        retry_after = await self.client.eval(
            _CONSUME_WINDOW,
            1,
            self._key("hint-rate", user_id),
            window_seconds * 1000,
            limit,
            secrets.token_urlsafe(18),
        )
        return int(retry_after) if int(retry_after) > 0 else None

    @staticmethod
    def _check_lease(lease_ms: int, work_timeout_ms: int) -> None:
        # Caller must enforce an end-to-end timeout, including retries and cancellation.
        if not 1 <= work_timeout_ms <= lease_ms - 1_000:
            raise ValueError("Lease must exceed the bounded work timeout by at least 1000 ms.")

    async def acquire_singleflight(self, cache_key: str, *, work_timeout_ms: int) -> str | None:
        self._check_lease(self.singleflight_lease_ms, work_timeout_ms)
        token = secrets.token_urlsafe(24)
        acquired = await self.client.set(
            self._key("hint-lock", cache_key),
            token,
            nx=True,
            px=self.singleflight_lease_ms,
        )
        return token if acquired else None

    async def release_singleflight(self, cache_key: str, token: str) -> bool:
        released = await self.client.eval(
            _COMPARE_AND_DELETE, 1, self._key("hint-lock", cache_key), token
        )
        return bool(released)

    async def acquire_ai_slot(
        self, *, work_timeout_ms: int, limit: int = 8, lease_ms: int = 60_000
    ) -> str | None:
        if not 1 <= limit <= 64 or lease_ms < 5_000:
            raise ValueError("AI concurrency limit and lease must be positive and bounded.")
        lease_ms = min(lease_ms, 120_000)
        self._check_lease(lease_ms, work_timeout_ms)
        token = secrets.token_urlsafe(24)
        acquired = await self.client.eval(
            _ACQUIRE_AI_SLOT,
            2,
            f"{self.namespace}:ai-provider-slots",
            f"{self.namespace}:ai-provider-slot-policy",
            limit,
            lease_ms,
            token,
        )
        return token if int(acquired) == 1 else None

    async def release_ai_slot(self, token: str) -> None:
        await self.client.zrem(f"{self.namespace}:ai-provider-slots", token)

    def _provider_keys(self, provider: str) -> tuple[str, str]:
        if not provider or len(provider) > 64 or not provider.replace("_", "").isalnum():
            raise ValueError("Invalid provider key.")
        return (
            f"{self.namespace}:ai-breaker:{provider}",
            f"{self.namespace}:ai-probe:{provider}",
        )

    def _permit_key(self, provider: str, permit: str) -> str:
        if not permit or len(permit) > 128:
            raise ValueError("A valid provider permit is required.")
        return self._key("provider-permit", f"{provider}:{permit}")

    async def allow_provider(
        self,
        provider: str,
        *,
        work_timeout_ms: int,
    ) -> tuple[bool, str, str | None]:
        """Return an opaque single-use permit for every allowed provider call."""
        self._check_lease(self.half_open_lease_ms, work_timeout_ms)
        state_key, probe_key = self._provider_keys(provider)
        permit = secrets.token_urlsafe(24)
        result = await self.client.eval(
            _ALLOW_PROVIDER,
            3,
            state_key,
            probe_key,
            self._permit_key(provider, permit),
            permit,
            self.half_open_lease_ms,
        )
        allowed = bool(int(result[0]))
        state = result[1].decode() if isinstance(result[1], bytes) else str(result[1])
        self._publish_breaker(provider, state)
        return allowed, state, permit if allowed else None

    async def _complete_provider(
        self, provider: str, permit: str, *, success: bool, threshold: int, recovery_seconds: int
    ) -> str:
        state_key, probe_key = self._provider_keys(provider)
        state = await self.client.eval(
            _COMPLETE_PROVIDER,
            3,
            state_key,
            probe_key,
            self._permit_key(provider, permit),
            permit,
            "success" if success else "failure",
            threshold,
            recovery_seconds * 1000,
        )
        normalized = state.decode() if isinstance(state, bytes) else str(state)
        self._publish_breaker(provider, normalized)
        return normalized

    async def record_provider_success(self, provider: str, permit: str) -> str:
        return await self._complete_provider(
            provider, permit, success=True, threshold=1, recovery_seconds=1
        )

    async def record_provider_failure(
        self,
        provider: str,
        *,
        permit: str,
        failure_threshold: int,
        recovery_seconds: int,
    ) -> str:
        if not 1 <= failure_threshold <= 100 or not 1 <= recovery_seconds <= 3600:
            raise ValueError("Circuit breaker threshold and recovery must be positive and bounded.")
        return await self._complete_provider(
            provider,
            permit,
            success=False,
            threshold=failure_threshold,
            recovery_seconds=recovery_seconds,
        )

    async def release_provider_permit(self, provider: str, permit: str) -> None:
        """Abandon a cancelled call without changing breaker state."""
        _, probe_key = self._provider_keys(provider)
        await self.client.eval(
            _RELEASE_PROVIDER, 2, probe_key, self._permit_key(provider, permit), permit
        )

    def _publish_breaker(self, provider: str, state: str) -> None:
        if self.publish_breaker is not None:
            self.publish_breaker(provider, state)
