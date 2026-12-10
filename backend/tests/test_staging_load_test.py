import asyncio

import pytest

from scripts.staging_load_test import PROFILES, Phase, percentile, run_phase, validate_staging_url


@pytest.mark.parametrize(
    "url",
    [
        "http://tayar-staging.example.com",
        "https://api.tayar.ai",
        "https://app.tayar.ai",
        "https://staging.example.com/path?token=secret",
        "https://user:pass@staging.example.com",
        "https://example.com",
        "https://localhost",
        "https://latest-api.tayar.ai",
        "https://staging.example.internal",
    ],
)
def test_staging_target_guard_rejects_unsafe_urls(url):
    with pytest.raises(ValueError):
        validate_staging_url(url)


def test_staging_target_guard_accepts_https_staging_host():
    assert validate_staging_url("https://tayar-staging.onrender.com/") == "https://tayar-staging.onrender.com"
    assert validate_staging_url("https://api-qa.example.com") == "https://api-qa.example.com"


def test_load_profiles_are_bounded_and_percentile_is_stable():
    assert max(p.workers for phases in PROFILES.values() for p in phases) <= 20
    assert all(p.duration_seconds <= 120 for phases in PROFILES.values() for p in phases)
    assert percentile([], 0.95) == 0
    assert percentile([0.1, 0.2, 0.3, 0.4], 0.95) == 0.4


def test_load_phase_counts_each_failed_request_once():
    class FakeResponse:
        status_code = 503
        headers = {"X-Request-ID": "test-request", "Cache-Control": "public, max-age=300"}

    class FakeClient:
        async def get(self, url):
            return FakeResponse()

    result = asyncio.run(run_phase(FakeClient(), "https://tayar-staging.example.com", Phase("unit", 2, 0.01)))
    assert result["requests"] == 2
    assert result["error_count"] == 2
    assert result["error_rate"] == 1.0
