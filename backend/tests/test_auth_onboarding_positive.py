import pytest
from fastapi.testclient import TestClient

from app import firebase_auth, firestore_backend, main

USER = "11111111-1111-4111-8111-111111111111"


@pytest.mark.parametrize("upstream_status, upstream_body, expected_status", [
    (200, "verified-subject", 200),
    (200, "invalid-uuid", 502),
    (200, None, 502),
    (403, {"message": "private database detail"}, 503),
    (500, {"message": "private database detail"}, 503),
])
def test_onboarding_provider_contract(monkeypatch, upstream_status, upstream_body, expected_status):
    for key, value in {"FIREBASE_AUTH_ENABLED": "true", "SUPABASE_URL": "https://db.example",
                       "SUPABASE_ANON_KEY": "anon", "SUPABASE_SERVICE_ROLE_KEY": "service"}.items():
        monkeypatch.setenv(key, value)
    def verify(token, check_revoked):
        assert token == "verified-test-token"
        assert check_revoked is True
        return {"uid": "verified-subject"}
    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", verify)
    async def ensure(uid):
        assert uid == "verified-subject"
        if upstream_status != 200:
            raise RuntimeError("private database detail")
        return {"id": upstream_body}
    monkeypatch.setattr(firestore_backend, "ensure_user", ensure)
    with TestClient(main.app) as client:
        response = client.post("/v1/auth/onboard", json={}, headers={"Authorization": "Bearer verified-test-token"})
    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.json() == {"learner_id": "verified-subject"}
    else:
        assert response.json() == {"detail": ("Firebase learner identity is invalid." if expected_status == 502 else "Authentication service is temporarily unavailable.")}
        assert "private database detail" not in response.text
        assert "verified-test-token" not in response.text
