"""Bounded retry policy for safe upstream reads.

Only GET requests are retried. Mutations, token refreshes and billable AI POSTs
must use endpoint-specific idempotency/fallback semantics instead of blind replay.
"""
from __future__ import annotations

import asyncio
import math
import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Awaitable, Callable

import httpx
from prometheus_client import Counter

UPSTREAM_RETRIES = Counter(
    "tayar_upstream_retries_total",
    "Bounded retries performed for safe upstream GET requests",
    ["reason"],
)
RETRYABLE_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504})
RETRYABLE_ERRORS = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    httpx.RemoteProtocolError,
)
RETRYABLE_EXCEPTIONS = RETRYABLE_ERRORS + (asyncio.TimeoutError,)


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        seconds = float(value)
        return max(0.0, seconds) if math.isfinite(seconds) else None
    except (TypeError, ValueError):
        try:
            parsed = parsedate_to_datetime(value)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return max(0.0, (parsed - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


async def safe_get(
    client: Any,
    url: str,
    *,
    max_attempts: int = 3,
    base_delay_seconds: float = 0.15,
    max_delay_seconds: float = 1.5,
    max_elapsed_seconds: float = 15.0,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    jitter: Callable[[float, float], float] = random.uniform,
    **kwargs: Any,
) -> httpx.Response:
    """GET with bounded exponential backoff + jitter; returns final HTTP response.

    Retries only transient network failures and selected transient status codes.
    Retry-After is respected only when it fits inside the configured delay budget;
    otherwise the response is returned immediately for the caller to handle.
    """
    if max_attempts < 1 or max_attempts > 3:
        raise ValueError("max_attempts must be between 1 and 3")
    if (
        not all(math.isfinite(v) for v in (base_delay_seconds, max_delay_seconds, max_elapsed_seconds))
        or base_delay_seconds < 0 or max_delay_seconds < 0 or max_elapsed_seconds <= 0
    ):
        raise ValueError("retry delays must be non-negative and max_elapsed_seconds must be positive")

    loop = asyncio.get_running_loop()
    deadline = loop.time() + max_elapsed_seconds
    for attempt in range(max_attempts):
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise asyncio.TimeoutError("safe_get exceeded its total time budget")
        try:
            response = await asyncio.wait_for(client.get(url, **kwargs), timeout=remaining)
        except RETRYABLE_EXCEPTIONS as exc:
            if attempt == max_attempts - 1:
                raise
            UPSTREAM_RETRIES.labels("network_error").inc()
            delay = min(max_delay_seconds, base_delay_seconds * (2 ** attempt))
            delay = min(max_delay_seconds, delay * jitter(0.5, 1.5))
            if delay >= deadline - loop.time():
                raise asyncio.TimeoutError("safe_get retry would exceed its total time budget") from exc
            await sleep(delay)
            continue

        if response.status_code not in RETRYABLE_STATUSES or attempt == max_attempts - 1:
            return response

        retry_after = _retry_after_seconds(response.headers.get("Retry-After"))
        if retry_after is not None and retry_after > max_delay_seconds:
            return response

        delay = min(max_delay_seconds, base_delay_seconds * (2 ** attempt))
        delay = min(max_delay_seconds, delay * jitter(0.5, 1.5))
        if retry_after is not None:
            delay = max(delay, retry_after)
        if delay >= deadline - loop.time():
            return response

        # Release the response stream/connection only when another attempt will run.
        # If we return the final response, its body must remain readable by the caller.
        close_response = getattr(response, "aclose", None)
        if close_response is not None:
            await close_response()

        reason = "http_429" if response.status_code == 429 else "http_5xx_or_timeout"
        UPSTREAM_RETRIES.labels(reason).inc()
        await sleep(delay)

    raise RuntimeError("safe_get exhausted without a response")
