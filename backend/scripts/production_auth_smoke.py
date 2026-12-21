"""Run solely with a dedicated, empty production synthetic Firebase account.

Only GET requests are sent; resolving the synthetic identity may initialize its
learner profile. Never print credentials, claims, response bodies or user IDs.
"""
import base64
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ORIGIN = "https://tayar-ai-api.onrender.com"
PROJECT = "tayar-ai-9"


def validate_test_token(token, expected_uid, now):
    """Untrusted claim preflight prevents sending another account's token.
    The production API, not this preflight, cryptographically verifies it.
    """
    if (not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token)
            or len(token) > 12000 or not expected_uid):
        raise ValueError("Missing or malformed dedicated synthetic credentials")
    try:
        segment = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        if (not isinstance(claims, dict) or claims.get("sub") != expected_uid
                or claims.get("aud") != PROJECT or claims.get("iss") != f"https://securetoken.google.com/{PROJECT}"
                or type(claims.get("exp")) is not int or claims["exp"] <= now + 60):
            raise ValueError
    except (ValueError, TypeError, UnicodeError, OverflowError):
        raise ValueError("Synthetic token identity, project or expiry mismatch") from None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Unexpected redirect; no credentials forwarded")


def request_json(path, token=None):
    headers = {"Accept": "application/json", "Cache-Control": "no-cache"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    request = Request(ORIGIN + path, headers=headers, method="GET")
    try:
        response = build_opener(NoRedirect()).open(request, timeout=30)
    except HTTPError as error:
        with error:
            return error.code, None
    with response:
        data = response.read(256001)
        if len(data) > 256000:
            raise RuntimeError("Unexpected response size")
        return response.status, json.loads(data)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(token, expected_uid, request=request_json, now=None):
    validate_test_token(token, expected_uid, int(time.time()) if now is None else now)
    code, config = request("/v1/config")
    require(code == 200 and isinstance(config, dict) and config.get("firebase_project_id") == PROJECT
            and config.get("data_backend") == "firestore", "Production Firebase configuration mismatch")
    summary = "/v1/attempts/summary?exam_id=rrb_ntpc"
    history = "/v1/attempts/history?exam_id=rrb_ntpc&limit=1"
    for path in (summary, history):
        require(request(path)[0] == 401, "Anonymous access was not rejected")
        require(request(path, "invalid-synthetic-token")[0] == 401, "Invalid token was not rejected")
    status, body = request(summary, token)
    require(status == 200 and isinstance(body, dict) and body.get("exam_id") == "rrb_ntpc"
            and type(body.get("total_attempts")) is int and body["total_attempts"] == 0,
            "Authenticated synthetic summary did not match empty-account contract")
    status, body = request(history, token)
    require(status == 200 and isinstance(body, dict) and body.get("exam_id") == "rrb_ntpc"
            and body.get("attempts") == [], "Authenticated synthetic history did not match empty-account contract")


def main():
    if os.getenv("GITHUB_REF") != "refs/heads/main" or os.getenv("AUTH_SMOKE_CONFIRM") != "I_CONFIRM_SYNTHETIC_PROD_ACCOUNT":
        raise SystemExit("Protected main-only synthetic account confirmation required")
    try:
        verify(os.getenv("PROD_AUTH_TEST_ID_TOKEN"), os.getenv("PROD_AUTH_TEST_UID"))
    except Exception:
        # Avoid exception text/tracebacks containing provider response or bearer data.
        raise SystemExit("Production synthetic authentication smoke failed; check protected configuration or API health") from None
    print("Hosted production Firebase bearer acceptance passed: valid token, anonymous/invalid rejection and empty synthetic account reads.")
    print("Scope: API bearer acceptance only; not physical-device sign-in, payment or full release approval.")


if __name__ == "__main__":
    main()
