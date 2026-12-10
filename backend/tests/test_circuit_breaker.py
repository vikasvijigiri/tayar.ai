from app.circuit_breaker import CircuitBreaker


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_circuit_breaker_opens_after_threshold_and_closes_after_successful_probe():
    clock = FakeClock()
    breaker = CircuitBreaker(
        failure_threshold=2,
        recovery_timeout_seconds=5,
        clock=clock,
    )

    assert breaker.state() == "closed"
    assert breaker.allow_request("groq")
    breaker.record_failure("groq")
    assert breaker.state() == "closed"

    assert breaker.allow_request("groq")
    breaker.record_failure("groq")
    assert breaker.state() == "open"
    assert not breaker.allow_request("groq")

    clock.advance(5)
    assert breaker.state() == "half_open"
    assert breaker.allow_request("groq")
    assert not breaker.allow_request("groq")

    breaker.record_success("groq")
    assert breaker.state() == "closed"
    assert breaker.allow_request("groq")


def test_failed_half_open_probe_reopens_circuit_with_new_recovery_window():
    clock = FakeClock()
    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout_seconds=5,
        clock=clock,
    )

    assert breaker.allow_request("gemini")
    breaker.record_failure("gemini")
    assert breaker.state() == "open"

    clock.advance(5)
    assert breaker.allow_request("gemini")
    breaker.record_failure("gemini")
    assert breaker.state() == "open"
    assert not breaker.allow_request("gemini")


def test_releasing_unstarted_half_open_probe_allows_next_request():
    clock = FakeClock()
    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout_seconds=5,
        clock=clock,
    )
    assert breaker.allow_request("cerebras")
    breaker.record_failure("cerebras")
    clock.advance(5)

    assert breaker.allow_request("cerebras")
    breaker.release_probe("cerebras")
    assert breaker.allow_request("cerebras")


def test_circuit_breaker_rejects_invalid_configuration():
    try:
        CircuitBreaker(failure_threshold=0)
    except ValueError as exc:
        assert "failure_threshold" in str(exc)
    else:
        raise AssertionError("expected invalid failure threshold to be rejected")

    try:
        CircuitBreaker(recovery_timeout_seconds=0)
    except ValueError as exc:
        assert "recovery_timeout_seconds" in str(exc)
    else:
        raise AssertionError("expected invalid recovery timeout to be rejected")
