import asyncio

import httpx
import pytest

from scripts.staging_load_test import (
    PROFILES,
    Phase,
    percentile,
    run_phase,
    validate_staging_target,
    validate_staging_url,
    verify_staging_identity,
)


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
        "https://tayar-ai-api.onrender.com",
        "https://staging.example.com/path",
        "https://staging.example.com:8443",
        "https://latest-api.tayar.ai",
        "https://staging.example.internal",
        "https://qaexample.com",
    ],
)
def test_staging_target_guard_rejects_unsafe_urls(url):
    with pytest.raises(ValueError):
        validate_staging_url(url)


def test_staging_target_guard_accepts_https_staging_host():
    assert validate_staging_url("https://tayar-staging.onrender.com/") == "https://tayar-staging.onrender.com"
    assert validate_staging_url("https://api-qa.example.com") == "https://api-qa.example.com"
    assert validate_staging_url("https://tayar-qa-api.example.com") == "https://tayar-qa-api.example.com"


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


QA = "https://tayar-staging.onrender.com"
SHA = "a" * 40


@pytest.mark.parametrize("approved,sha", [("", SHA), ("https://other-test.example", SHA), (QA, "short"), (QA, "x" * 40)])
def test_staging_target_must_match_approved_origin_and_commit(approved, sha):
    with pytest.raises(ValueError):
        validate_staging_target(QA, approved, sha)


def test_staging_target_accepts_exact_approval():
    assert validate_staging_target(QA, QA + "/", SHA) == QA


@pytest.mark.parametrize("status,body", [
    (200, {"environment": "production", "revision": SHA}),
    (200, {"environment": "staging", "revision": "b" * 40}),
    (302, {"environment": "staging", "revision": SHA}),
    (200, {"environment": "staging", "revision": SHA, "unexpected": True}),
])
def test_identity_guard_blocks_wrong_target(status, body):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(status, json=body))) as client:
            with pytest.raises(RuntimeError, match="refusing load"):
                await verify_staging_identity(client, QA, SHA)
    asyncio.run(run())


def test_identity_guard_passes_exact_revision():
    def handler(request):
        assert request.url == httpx.URL(f"{QA}/health/identity")
        return httpx.Response(200, json={"environment": "staging", "revision": SHA})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await verify_staging_identity(client, QA, SHA)
    asyncio.run(run())
