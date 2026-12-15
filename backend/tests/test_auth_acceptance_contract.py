"""AUTH-01/04: proposed explicit onboarding contract; RED until implemented."""
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app


def test_onboarding_contract_is_registered():
    with TestClient(app) as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
    operation = response.json()["paths"]["/v1/auth/onboard"]["post"]
    assert "401" in operation["responses"]
    assert "503" in operation["responses"]


def test_onboarding_requires_credentials():
    with TestClient(app) as client:
        response = client.post("/v1/auth/onboard", json={})
    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer access token required."}
    assert response.headers.get("www-authenticate") == "Bearer"


def test_onboarding_rejects_client_supplied_identity(monkeypatch):
    from app import firebase_auth, main
    monkeypatch.setenv("FIREBASE_AUTH_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_URL", "https://db.example")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service")
    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token",
                        lambda *args, **kwargs: {"uid": "verified-subject"})
    def forbidden_pool(*args, **kwargs):
        raise AssertionError("Invalid request must not access database")
    monkeypatch.setattr(main, "pooled_http_client", forbidden_pool)
    with TestClient(app) as client:
        response = client.post(
            "/v1/auth/onboard",
            headers={"Authorization": "Bearer verified-test-token"},
            json={"app_user_id": str(UUID(int=1))},
        )
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid onboarding request."}
    assert "verified-test-token" not in response.text
    assert str(UUID(int=1)) not in response.text
