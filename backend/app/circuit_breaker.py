"""Bounded process-local circuit breaker for unreliable upstream dependencies."""
from __future__ import annotations

from threading import Lock
from time import monotonic
from typing import Callable

from prometheus_client import Gauge

AI_PROVIDER_CIRCUIT_STATE = Gauge(
    "tayar_ai_provider_circuit_state",
    "One-hot circuit breaker state for each AI provider (closed/open/half_open)",
    ["provider", "state"],
)
_STATES = ("closed", "open", "half_open")


class CircuitBreaker:
    """Small thread-safe breaker with one bounded half-open probe."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        recovery_timeout_seconds: float = 30.0,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if recovery_timeout_seconds <= 0:
            raise ValueError("recovery_timeout_seconds must be positive")
        self.failure_threshold = failure_threshold
        self.recovery_timeout_seconds = recovery_timeout_seconds
        self._clock = clock
        self._lock = Lock()
        self._failures = 0
        self._opened_at: float | None = None
        self._half_open_probe_in_flight = False

    def _state_unlocked(self) -> str:
        if self._opened_at is None:
            return "closed"
        if self._clock() - self._opened_at >= self.recovery_timeout_seconds:
            return "half_open"
        return "open"

    def state(self) -> str:
        with self._lock:
            return self._state_unlocked()

    def _publish_state(self, provider: str, state: str) -> None:
        for candidate in _STATES:
            AI_PROVIDER_CIRCUIT_STATE.labels(provider, candidate).set(
                1 if candidate == state else 0
            )

    def allow_request(self, provider: str) -> bool:
        with self._lock:
            if self._opened_at is None:
                allowed = True
                state = "closed"
            elif self._clock() - self._opened_at < self.recovery_timeout_seconds:
                allowed = False
                state = "open"
            elif self._half_open_probe_in_flight:
                allowed = False
                state = "half_open"
            else:
                self._half_open_probe_in_flight = True
                allowed = True
                state = "half_open"
        self._publish_state(provider, state)
        return allowed

    def record_success(self, provider: str) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None
            self._half_open_probe_in_flight = False
        self._publish_state(provider, "closed")

    def record_failure(self, provider: str) -> None:
        with self._lock:
            self._failures += 1
            self._half_open_probe_in_flight = False
            if self._failures >= self.failure_threshold:
                self._opened_at = self._clock()
            state = self._state_unlocked()
        self._publish_state(provider, state)

    def release_probe(self, provider: str) -> None:
        """Release a half-open reservation when no upstream request was attempted."""
        with self._lock:
            self._half_open_probe_in_flight = False
            state = self._state_unlocked()
        self._publish_state(provider, state)
