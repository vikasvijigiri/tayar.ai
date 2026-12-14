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


def test_onboarding_rejects_client_supplied_identity():
    with TestClient(app) as client:
        response = client.post(
            "/v1/auth/onboard",
            headers={"Authorization": "Bearer invalid-test-token"},
            json={"app_user_id": str(UUID(int=1))},
        )
    assert response.status_code in (401, 422)
    assert "app_user_id" not in response.json() or response.status_code == 422
    assert "invalid-test-token" not in response.text
