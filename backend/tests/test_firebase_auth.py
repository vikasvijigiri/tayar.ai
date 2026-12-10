import pytest

from app import firebase_auth


def test_firebase_project_id_is_required(monkeypatch):
    firebase_auth.get_firebase_app.cache_clear()
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    with pytest.raises(firebase_auth.FirebaseAuthConfigurationError):
        firebase_auth.get_firebase_app()
    firebase_auth.get_firebase_app.cache_clear()


def test_firebase_id_token_requires_nonempty_string():
    with pytest.raises(firebase_auth.FirebaseTokenError):
        firebase_auth.verify_firebase_id_token("")


def test_firebase_verifier_returns_only_verified_claims(monkeypatch):
    class FakeApp:
        name = "test"

    calls = []
    monkeypatch.setattr(firebase_auth, "get_firebase_app", lambda: FakeApp())

    def fake_verify(token, app, check_revoked):
        calls.append((token, app, check_revoked))
        return {"uid": "firebase-user-123", "email": "learner@example.com"}

    monkeypatch.setattr(firebase_auth.auth, "verify_id_token", fake_verify)
    claims = firebase_auth.verify_firebase_id_token("signed-token")
    assert claims["uid"] == "firebase-user-123"
    assert calls[0][0] == "signed-token"
    assert calls[0][2] is True


def test_firebase_verifier_rejects_token_without_uid(monkeypatch):
    monkeypatch.setattr(firebase_auth, "get_firebase_app", lambda: object())
    monkeypatch.setattr(firebase_auth.auth, "verify_id_token", lambda *args, **kwargs: {"email": "a@b.com"})
    with pytest.raises(firebase_auth.FirebaseTokenError):
        firebase_auth.verify_firebase_id_token("signed-token")


def test_firebase_verifier_translates_admin_sdk_errors(monkeypatch):
    from firebase_admin.auth import InvalidIdTokenError

    monkeypatch.setattr(firebase_auth, "get_firebase_app", lambda: object())

    def fail(*args, **kwargs):
        raise InvalidIdTokenError("invalid")

    monkeypatch.setattr(firebase_auth.auth, "verify_id_token", fail)
    with pytest.raises(firebase_auth.FirebaseTokenError):
        firebase_auth.verify_firebase_id_token("bad-token")
