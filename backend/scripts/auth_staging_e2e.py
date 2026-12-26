"""Dedicated staging only. Requires two real Firebase ID tokens in environment."""
import argparse
import base64
import json
import os
import re
import statistics
import time
from urllib.parse import urlsplit

import httpx

PRODUCTION_FIREBASE_PROJECT = "tayar-ai-9"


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


def validate_test_identity(token, expected_uid, project, now):
    """Check bounded untrusted claims before sending a token; the API verifies its signature."""
    if (not isinstance(expected_uid, str) or not 1 <= len(expected_uid) <= 128
            or expected_uid.strip() != expected_uid or "/" in expected_uid
            or expected_uid in {".", ".."}
            or not isinstance(token, str) or len(token) > 12000
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token)):
        raise ValueError("Dedicated staging identity configuration is invalid")
    try:
        segment = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        if (not isinstance(claims, dict) or claims.get("sub") != expected_uid
                or claims.get("aud") != project
                or claims.get("iss") != f"https://securetoken.google.com/{project}"
                or type(claims.get("exp")) is not int or claims["exp"] <= now + 60):
            raise ValueError
    except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError):
        raise ValueError("Dedicated staging token identity, project or expiry mismatch") from None


def verify_staging_project(client, expected_project):
    response = client.get("/v1/config")
    if response.status_code != 200:
        raise RuntimeError("Staging Firebase configuration unavailable; no writes allowed")
    body = response.json()
    if (not isinstance(body, dict) or body.get("firebase_project_id") != expected_project
            or body.get("data_backend") != "firestore"):
        raise RuntimeError("Staging Firebase project mismatch; no writes allowed")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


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
    project = os.environ.get("AUTH_TEST_FIREBASE_PROJECT_ID", "").strip()
    if not project or project == PRODUCTION_FIREBASE_PROJECT:
        parser.error("An approved, distinct Firebase staging project is required")
    tokens = [os.environ.get("AUTH_TEST_TOKEN_A", ""), os.environ.get("AUTH_TEST_TOKEN_B", "")]
    uids = [os.environ.get("AUTH_TEST_UID_A", ""), os.environ.get("AUTH_TEST_UID_B", "")]
    if not all(tokens + uids) or tokens[0] == tokens[1] or uids[0] == uids[1]:
        parser.error("Two distinct dedicated staging tokens and expected Firebase UIDs required")
    for token, uid in zip(tokens, uids, strict=True):
        try:
            validate_test_identity(token, uid, project, int(time.time()))
        except ValueError as exc:
            parser.error(str(exc))
    times = []
    with httpx.Client(base_url=base_url, timeout=20, follow_redirects=False) as client:
        verify_staging_identity(client, expected_sha, "staging")
        verify_staging_project(client, project)
        for token, uid in zip(tokens, uids, strict=True):
            headers = {"Authorization": "Bearer " + token}
            for _ in range(3):
                # Fail closed on a revision or project change before another write.
                verify_staging_identity(client, expected_sha, "staging")
                verify_staging_project(client, project)
                started = time.monotonic()
                response = client.post("/v1/auth/onboard", json={}, headers=headers)
                times.append(time.monotonic() - started)
                require(response.status_code == 200, "Onboarding failed")
                require(response.headers.get("content-type", "").startswith("application/json"),
                        "Onboarding returned non-JSON")
                # Firestore learner IDs are verified Firebase UIDs, not legacy UUIDs.
                require(response.json() == {"learner_id": uid},
                        "Onboarding learner identity mismatch")
        verify_staging_identity(client, expected_sha, "staging")
        verify_staging_project(client, project)
        response = client.post("/v1/auth/onboard", json={}, headers={"Authorization": "Bearer invalid-test-token"})
        require(response.status_code == 401, "Invalid staging token was not refused")
        require(isinstance(response.json(), dict) and set(response.json()) == {"detail"},
                "Invalid staging token response mismatch")
        require("invalid-test-token" not in response.text, "Error response leaked token")
    print({"distinct_identities": True, "stable_retries": True, "requests": len(times),
           "median_ms": round(statistics.median(times)*1000), "max_ms": round(max(times)*1000)})
    print("Not a cross-record authorization test or load test; database and device evidence still required.")


if __name__ == "__main__":
    main()
