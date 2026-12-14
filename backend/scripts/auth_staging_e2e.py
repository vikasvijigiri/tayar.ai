"""Dedicated staging only. Requires two real Firebase ID tokens in environment."""
import argparse
import os
import statistics
import time
from urllib.parse import urlsplit
from uuid import UUID

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    parsed = urlsplit(args.base_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.hostname == "tayar-ai-api.onrender.com":
        parser.error("Dedicated HTTPS staging required; production prohibited")
    if os.environ.get("AUTH_TEST_STAGING_CONFIRMED") != "yes":
        parser.error("Explicit staging confirmation required")
    tokens = [os.environ["AUTH_TEST_TOKEN_A"], os.environ["AUTH_TEST_TOKEN_B"]]
    assert tokens[0] != tokens[1]
    ids = []
    times = []
    with httpx.Client(base_url=args.base_url, timeout=20, follow_redirects=False) as client:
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
