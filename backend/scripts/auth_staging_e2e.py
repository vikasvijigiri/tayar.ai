"""Dedicated staging only. Requires two real Firebase ID tokens in environment."""
import argparse
import os
import statistics
import time
from urllib.parse import urlsplit
from uuid import UUID

import httpx


def validate_staging_url(base_url, approved_url):
    parsed = urlsplit(base_url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")
            or parsed.hostname == "tayar-ai-api.onrender.com"
            or not approved_url or base_url.rstrip("/") != approved_url.rstrip("/")):
        raise ValueError("Exact approved HTTPS staging origin required")
    return base_url.rstrip("/")


def verify_staging_identity(client, expected_sha, expected_environment):
    response = client.get("/health/identity")
    if response.status_code != 200 or response.json() != {
        "environment": expected_environment, "revision": expected_sha
    } or expected_environment != "staging":
        raise RuntimeError("Staging identity or revision mismatch; no writes allowed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    try:
        base_url = validate_staging_url(args.base_url, os.environ.get("AUTH_TEST_STAGING_URL"))
    except ValueError as exc:
        parser.error(str(exc))
    expected_sha = os.environ.get("AUTH_TEST_EXPECTED_SHA", "")
    if len(expected_sha) != 40 or any(c not in "0123456789abcdef" for c in expected_sha):
        parser.error("Exact candidate SHA required")
    if os.environ.get("AUTH_TEST_STAGING_CONFIRMED") != "yes":
        parser.error("Explicit staging confirmation required")
    tokens = [os.environ["AUTH_TEST_TOKEN_A"], os.environ["AUTH_TEST_TOKEN_B"]]
    if not tokens[0] or not tokens[1] or tokens[0] == tokens[1]:
        parser.error("Two distinct test tokens required")
    ids = []
    times = []
    with httpx.Client(base_url=base_url, timeout=20, follow_redirects=False) as client:
        verify_staging_identity(client, expected_sha, "staging")
        for token in tokens:
            headers = {"Authorization": "Bearer " + token}
            results = []
            for _ in range(3):
                started = time.monotonic()
                response = client.post("/v1/auth/onboard", json={}, headers=headers)
                times.append(time.monotonic() - started)
                assert response.status_code == 200, "Onboarding failed"
                assert response.headers.get("content-type", "").startswith("application/json")
                body = response.json()
                assert set(body) == {"learner_id"}
                results.append(str(UUID(body["learner_id"])))
            assert len(set(results)) == 1, "Identity changed on retry"
            ids.append(results[0])
        assert ids[0] != ids[1], "Distinct test users share identity"
        response = client.post("/v1/auth/onboard", json={}, headers={"Authorization": "Bearer invalid-test-token"})
        assert response.status_code == 401
        assert set(response.json()) == {"detail"}
        assert "invalid-test-token" not in response.text
    print({"distinct_identities": True, "stable_retries": True, "requests": len(times),
           "median_ms": round(statistics.median(times)*1000), "max_ms": round(max(times)*1000)})
    print("Not a cross-record authorization test or load test; database and device evidence still required.")


if __name__ == "__main__":
    main()
