import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize("environment", [None, "production", "development", "STAGING"])
def test_identity_disabled_outside_staging(monkeypatch, environment):
    monkeypatch.setenv("RENDER_GIT_COMMIT", "a" * 40)
    if environment is None:
        monkeypatch.delenv("APP_ENVIRONMENT", raising=False)
    else:
        monkeypatch.setenv("APP_ENVIRONMENT", environment)
    response = TestClient(app).get("/health/identity")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not found."}


@pytest.mark.parametrize("revision", ["", "short", "z" * 40, "a" * 41])
def test_identity_requires_valid_revision(monkeypatch, revision):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("RENDER_GIT_COMMIT", revision)
    response = TestClient(app).get("/health/identity")
    assert response.status_code == 503
    assert response.json() == {"detail": "Staging revision unavailable."}


def test_identity_returns_exact_nonsecret_contract(monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("RENDER_GIT_COMMIT", "a" * 40)
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "not-a-real-secret")
    response = TestClient(app).get("/health/identity")
    assert response.status_code == 200
    assert response.json() == {"environment": "staging", "revision": "a" * 40}
    assert response.headers["cache-control"] == "no-store"
    assert "not-a-real-secret" not in response.text
