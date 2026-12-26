"""Offline regressions for the actual Firestore release-acceptance contracts."""
import base64
import json
import sys
import time

import httpx
import pytest

from scripts import auth_live_smoke, auth_staging_e2e

ORIGIN = "https://tayar-test.example"
QA_PROJECT = "qa-tayar-isolated"
SHA = "a" * 40
UIDS = ("syntheticQaA7f", "syntheticQaB8g")
REAL_CLIENT = httpx.Client


def config(project):
    return {
        "supported_exams": [
            {"id": "rrb_ntpc", "name": "RRB NTPC", "status": "published"},
            {"id": "ssc_cgl", "name": "SSC CGL", "status": "catalogue"},
            {"id": "ssc_chsl", "name": "SSC CHSL", "status": "catalogue"},
        ],
        "adaptive_metrics": [
            "overall_accuracy", "last_5_accuracy", "weakness", "retention", "time_efficiency",
        ],
        "ai_enabled": False,
        "data_backend": "firestore",
        "firebase_project_id": project,
        "learner_services_enabled": True,
    }


def jwt(uid, project):
    payload = json.dumps({
        "sub": uid, "aud": project, "iss": "https://securetoken.google.com/" + project,
        "exp": int(time.time()) + 3600,
    }).encode()
    return "eyJhbGciOiJSUzI1NiJ9." + base64.urlsafe_b64encode(payload).decode().rstrip("=") + ".c2ln"


def mock_client(monkeypatch, module, handler):
    def factory(*args, **kwargs):
        return REAL_CLIENT(*args, **kwargs, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(module.httpx, "Client", factory)


def configure_staging(monkeypatch, tokens=None):
    tokens = tokens or tuple(jwt(uid, QA_PROJECT) for uid in UIDS)
    values = {
        "AUTH_TEST_STAGING_URL": ORIGIN,
        "AUTH_TEST_EXPECTED_SHA": SHA,
        "AUTH_TEST_STAGING_CONFIRMED": "yes",
        "AUTH_TEST_FIREBASE_PROJECT_ID": QA_PROJECT,
        "AUTH_TEST_UID_A": UIDS[0],
        "AUTH_TEST_UID_B": UIDS[1],
        "AUTH_TEST_TOKEN_A": tokens[0],
        "AUTH_TEST_TOKEN_B": tokens[1],
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(sys, "argv", ["auth_staging_e2e.py", "--base-url", ORIGIN])
    return tokens


def test_live_smoke_validates_current_firestore_config(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["auth_live_smoke.py", "--base-url", ORIGIN])

    def handler(request):
        if request.url.path == "/v1/config":
            return httpx.Response(200, json=config(QA_PROJECT))
        assert request.url.path == "/v1/auth/link"
        return httpx.Response(401, json={"detail": "Firebase bearer token and legacy Supabase session are both required."})

    mock_client(monkeypatch, auth_live_smoke, handler)
    auth_live_smoke.main()
    assert "supabase_anon_key" not in capsys.readouterr().out


def test_staging_accepts_firestore_native_uids(monkeypatch, capsys):
    tokens = configure_staging(monkeypatch)
    operations = []

    def handler(request):
        path = request.url.path
        if path == "/health/identity":
            return httpx.Response(200, json={"environment": "staging", "revision": SHA})
        if path == "/v1/config":
            return httpx.Response(200, json=config(QA_PROJECT))
        assert path == "/v1/auth/onboard"
        header = request.headers.get("authorization")
        if header == "Bearer invalid-test-token":
            return httpx.Response(401, json={"detail": "Invalid or expired access token."})
        index = [f"Bearer {token}" for token in tokens].index(header)
        operations.append(index)
        return httpx.Response(200, json={"learner_id": UIDS[index]})

    mock_client(monkeypatch, auth_staging_e2e, handler)
    auth_staging_e2e.main()
    assert operations == [0, 0, 0, 1, 1, 1]
    output = capsys.readouterr().out
    assert all(uid not in output for uid in UIDS)
    assert all(token not in output for token in tokens)


@pytest.mark.parametrize("bad_token", [
    jwt(UIDS[0], "tayar-ai-9"),
    jwt("unexpected-uid", QA_PROJECT),
    "malformed-token",
])
def test_staging_rejects_wrong_identity_before_writes(monkeypatch, bad_token):
    configure_staging(monkeypatch, (bad_token, jwt(UIDS[1], QA_PROJECT)))
    posts = []

    def handler(request):
        if request.method == "POST":
            posts.append(request.url.path)
        if request.url.path == "/health/identity":
            return httpx.Response(200, json={"environment": "staging", "revision": SHA})
        return httpx.Response(200, json=config(QA_PROJECT))

    mock_client(monkeypatch, auth_staging_e2e, handler)
    with pytest.raises((SystemExit, RuntimeError, ValueError)):
        auth_staging_e2e.main()
    assert not posts


def test_staging_rejects_wrong_project_config_before_writes(monkeypatch):
    configure_staging(monkeypatch)
    posts = []

    def handler(request):
        if request.method == "POST":
            posts.append(request.url.path)
        if request.url.path == "/health/identity":
            return httpx.Response(200, json={"environment": "staging", "revision": SHA})
        return httpx.Response(200, json=config("tayar-ai-9"))

    mock_client(monkeypatch, auth_staging_e2e, handler)
    with pytest.raises((SystemExit, RuntimeError, ValueError)):
        auth_staging_e2e.main()
    assert not posts
