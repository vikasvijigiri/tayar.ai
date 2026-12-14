import pytest

from app import firebase_auth


@pytest.mark.parametrize("token", [None, "", " ", "\t\n", 123, [], {}])
def test_empty_or_non_string_token_never_reaches_provider(monkeypatch, token):
    def unexpected():
        pytest.fail("Invalid token reached provider initialization")
    monkeypatch.setattr(firebase_auth, "get_firebase_app", unexpected)
    with pytest.raises(firebase_auth.FirebaseTokenError):
        firebase_auth.verify_firebase_id_token(token)


@pytest.mark.parametrize("uid", [None, "", " ", 123, [], {}])
def test_invalid_verified_uid_rejected(monkeypatch, uid):
    monkeypatch.setattr(firebase_auth, "get_firebase_app", lambda: object())
    monkeypatch.setattr(firebase_auth.auth, "verify_id_token", lambda *a, **kw: {"uid": uid})
    with pytest.raises(firebase_auth.FirebaseTokenError):
        firebase_auth.verify_firebase_id_token("test-token")


def test_provider_unavailable_is_not_invalid_user_credentials(monkeypatch):
    from firebase_admin.exceptions import UnavailableError
    monkeypatch.setattr(firebase_auth, "get_firebase_app", lambda: object())
    def unavailable(*args, **kwargs):
        raise UnavailableError("private upstream outage")
    monkeypatch.setattr(firebase_auth.auth, "verify_id_token", unavailable)
    with pytest.raises(firebase_auth.FirebaseAuthConfigurationError):
        firebase_auth.verify_firebase_id_token("test-token")
