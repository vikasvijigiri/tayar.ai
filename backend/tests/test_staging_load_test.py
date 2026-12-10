import pytest

from scripts.staging_load_test import PROFILES, percentile, validate_staging_url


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
    ],
)
def test_staging_target_guard_rejects_unsafe_urls(url):
    with pytest.raises(ValueError):
        validate_staging_url(url)


def test_staging_target_guard_accepts_https_staging_host():
    assert validate_staging_url("https://tayar-staging.onrender.com/") == "https://tayar-staging.onrender.com"


def test_load_profiles_are_bounded_and_percentile_is_stable():
    assert max(p.workers for phases in PROFILES.values() for p in phases) <= 20
    assert all(p.duration_seconds <= 120 for phases in PROFILES.values() for p in phases)
    assert percentile([], 0.95) == 0
    assert percentile([0.1, 0.2, 0.3, 0.4], 0.95) == 0.4
