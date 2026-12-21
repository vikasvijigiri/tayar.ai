import base64
import json

import pytest

from scripts.production_auth_smoke import PROJECT, validate_test_token, verify

NOW = 1000


def token(**changes):
    claims = {"sub": "synthetic-user", "aud": PROJECT,
              "iss": f"https://securetoken.google.com/{PROJECT}", "exp": NOW + 1800, **changes}
    return "e30." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".sig"


def test_preflight_requires_exact_subject_project_and_future_expiry():
    validate_test_token(token(), "synthetic-user", NOW)
    for change in ({"sub": "another-user"}, {"aud": "another-project"},
                   {"iss": "https://other.example"}, {"exp": NOW + 30}, {"exp": True}):
        with pytest.raises(ValueError):
            validate_test_token(token(**change), "synthetic-user", NOW)


def test_verified_empty_synthetic_account_and_anonymous_rejection():
    def request(path, bearer=None):
        if path == "/v1/config":
            return 200, {"firebase_project_id": PROJECT, "data_backend": "firestore"}
        if bearer != token():
            return 401, None
        if "summary" in path:
            return 200, {"exam_id": "rrb_ntpc", "total_attempts": 0}
        return 200, {"exam_id": "rrb_ntpc", "attempts": []}
    verify(token(), "synthetic-user", request, NOW)


def test_wrong_project_refuses_to_send_bearer():
    def wrong_project(path, bearer=None):
        assert bearer is None
        return 200, {"firebase_project_id": "different", "data_backend": "firestore"}
    with pytest.raises(RuntimeError):
        verify(token(), "synthetic-user", wrong_project, NOW)


def test_nonempty_account_fails_closed():
    def request(path, bearer=None):
        if path == "/v1/config":
            return 200, {"firebase_project_id": PROJECT, "data_backend": "firestore"}
        if bearer != token():
            return 401, None
        return 200, {"exam_id": "rrb_ntpc", "total_attempts": 1}
    with pytest.raises(RuntimeError):
        verify(token(), "synthetic-user", request, NOW)
