"""Develop-only Redis coordination prototype; never imported by production runtime.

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
    redis.call('DEL', victim_key)
    redis.call('ZREM', KEYS[2], victim)
    if redis.call('HGET', KEYS[4], victim_key) == victim then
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
    return {1, 'half_open'}
  end
  return {0, 'half_open'}
end
return {1, 'closed'}
"""

_RECORD_PROVIDER_FAILURE = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local failures = redis.call('HINCRBY', KEYS[1], 'failures', 1)
local threshold = tonumber(ARGV[1])
local recovery_ms = tonumber(ARGV[2])
local state = 'closed'
redis.call('PEXPIRE', KEYS[1], recovery_ms * 2)
if failures >= threshold then
  redis.call('HSET', KEYS[1], 'open_until_ms', now + recovery_ms)
  redis.call('PEXPIRE', KEYS[1], recovery_ms * 2)
  state = 'open'
end
if ARGV[3] ~= '' and redis.call('GET', KEYS[2]) == ARGV[3] then
  redis.call('DEL', KEYS[2])
end
return state
"""

_RECORD_PROVIDER_SUCCESS = """
redis.call('DEL', KEYS[1])
if ARGV[1] ~= '' and redis.call('GET', KEYS[2]) == ARGV[1] then
  redis.call('DEL', KEYS[2])
end
return 1
"""


_ACQUIRE_AI_SLOT = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
local count = redis.call('ZCARD', KEYS[1])
if count >= tonumber(ARGV[1]) then
  return 0
end
redis.call('ZADD', KEYS[1], now + tonumber(ARGV[2]), ARGV[3])
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[2]) * 2)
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
            or any(not (character.isalnum() or character in ":-_.") for character in normalized_namespace)
        ):
            raise ValueError("Redis namespace must be an isolated test: or prototype: bounded identifier.")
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
            await self.client.delete(self._key("hint-cache", cache_key))
            return None
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("hint"), str)
            or not result.get("hint").strip()
            or (result.get("provider") is not None and not isinstance(result.get("provider"), str))
        ):
            await self.client.delete(self._key("hint-cache", cache_key))
            return None
        return {"hint": result["hint"], "provider": result.get("provider")}

    async def set_hint(self, cache_key: str, result: dict[str, str | None]) -> None:
        if (
            not isinstance(result.get("hint"), str)
            or not result["hint"].strip()
            or (result.get("provider") is not None and not isinstance(result.get("provider"), str))
        ):
            raise ValueError("Only validated hint results may be cached.")
        serialized = json.dumps(result, separators=(",", ":"), ensure_ascii=False)
        if len(serialized.encode("utf-8")) > 8192:
            raise ValueError("Hint cache payload exceeds the configured size limit.")
        await self.client.eval(
            _STORE_HINT,
            4,
            self._key("hint-cache", cache_key),
            f"{self.namespace}:hint-cache-index",
            f"{self.namespace}:hint-cache-sequence",
            f"{self.namespace}:hint-cache-members",
            serialized,
            self.hint_cache_ttl_seconds,
            self.hint_cache_max_entries,
        )

    async def consume_hint_request(self, user_id: str, *, limit: int = 10, window_seconds: int = 60) -> int | None:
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

    async def acquire_singleflight(self, cache_key: str) -> str | None:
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

    async def acquire_ai_slot(self, *, limit: int = 8, lease_ms: int = 60_000) -> str | None:
        if not 1 <= limit <= 64 or lease_ms < 5_000:
            raise ValueError("AI concurrency limit and lease must be positive and bounded.")
        lease_ms = min(lease_ms, 120_000)
        token = secrets.token_urlsafe(24)
        acquired = await self.client.eval(
            _ACQUIRE_AI_SLOT,
            1,
            f"{self.namespace}:ai-provider-slots",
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

    async def allow_provider(
        self,
        provider: str,
        *,
        probe_token: str,
        recovery_seconds: int,
    ) -> tuple[bool, str, str | None]:
        state_key, probe_key = self._provider_keys(provider)
        result = await self.client.eval(
            _ALLOW_PROVIDER,
            2,
            state_key,
            probe_key,
            probe_token,
            min(self.half_open_lease_ms, max(5_000, recovery_seconds * 1000)),
        )
        allowed = bool(int(result[0]))
        state = result[1].decode() if isinstance(result[1], bytes) else str(result[1])
        token = probe_token if allowed and state == "half_open" else None
        self._publish_breaker(provider, state)
        return allowed, state, token

    async def record_provider_success(self, provider: str, probe_token: str | None = None) -> None:
        state_key, probe_key = self._provider_keys(provider)
        await self.client.eval(
            _RECORD_PROVIDER_SUCCESS,
            2,
            state_key,
            probe_key,
            probe_token or "",
        )
        self._publish_breaker(provider, "closed")

    async def record_provider_failure(
        self,
        provider: str,
        *,
        failure_threshold: int,
        recovery_seconds: int,
        probe_token: str | None = None,
    ) -> str:
        if failure_threshold < 1 or recovery_seconds < 1:
            raise ValueError("Circuit breaker threshold and recovery must be positive.")
        state_key, probe_key = self._provider_keys(provider)
        state = await self.client.eval(
            _RECORD_PROVIDER_FAILURE,
            2,
            state_key,
            probe_key,
            failure_threshold,
            recovery_seconds * 1000,
            probe_token or "",
        )
        normalized = state.decode() if isinstance(state, bytes) else str(state)
        self._publish_breaker(provider, normalized)
        return normalized

    async def release_provider_probe(self, provider: str, probe_token: str | None) -> None:
        if not probe_token:
            return
        _, probe_key = self._provider_keys(provider)
        await self.client.eval(_COMPARE_AND_DELETE, 1, probe_key, probe_token)
        self._publish_breaker(provider, "half_open")

    def _publish_breaker(self, provider: str, state: str) -> None:
        if self.publish_breaker is not None:
            self.publish_breaker(provider, state)
