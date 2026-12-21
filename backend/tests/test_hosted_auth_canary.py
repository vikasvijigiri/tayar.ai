"""No real credentials, accounts, network requests or production writes."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from app import hosted_auth_canary as canary


def configuration():
    return {"HOSTED_AUTH_CANARY_ENABLED": "true",
            "HOSTED_AUTH_CANARY_CLIENT_KEY": "AIza" + "x" * 35,
            "RENDER_SERVICE_ID": canary.SERVICE, "RENDER_GIT_COMMIT": "a" * 40,
            "RENDER_GIT_BRANCH": "main", "RENDER_GIT_REPO_SLUG": "vikasvijigiri/tayar.ai",
            "FIREBASE_PROJECT_ID": canary.PROJECT, "DATA_BACKEND": "firestore"}


def user(**kwargs):
    fields = dict(uid=canary.UID, display_name=canary.LABEL, email=None, phone_number=None,
                  disabled=False, provider_data=[], custom_claims=None)
    return SimpleNamespace(**{**fields, **kwargs})


def test_canary_opt_in():
    assert canary.configured_key({}) is None
    assert canary.configured_key(configuration()) == configuration()["HOSTED_AUTH_CANARY_CLIENT_KEY"]


@pytest.mark.parametrize("overrides", [
    {"RENDER_SERVICE_ID": "other"}, {"RENDER_GIT_BRANCH": "feature"}, {"RENDER_GIT_REPO_SLUG": "other/repo"},
    {"IS_PULL_REQUEST": "true"}, {"RENDER_GIT_COMMIT": "bad"}, {"FIREBASE_PROJECT_ID": "other"},
    {"DATA_BACKEND": "supabase"}, {"APP_ENVIRONMENT": "staging"},
    {"FIRESTORE_EMULATOR_HOST": "localhost"}, {"FIREBASE_AUTH_EMULATOR_HOST": "localhost"},
    {"HOSTED_AUTH_CANARY_CLIENT_KEY": "bad"},
])
def test_canary_rejects_wrong_scope(overrides):
    with pytest.raises(RuntimeError):
        canary.configured_key({**configuration(), **overrides})


@pytest.mark.parametrize("fields", [
    {"uid": "someone"}, {"display_name": "Real User"}, {"email": "real@example.invalid"},
    {"phone_number": "+10000000000"}, {"disabled": True}, {"provider_data": [object()]},
    {"custom_claims": {"admin": True}},
])
def test_existing_user_collision_is_never_modified(fields):
    with patch.object(canary.auth, "get_user", return_value=user(**fields)), \
            patch.object(canary.auth, "create_user") as create:
        with pytest.raises(RuntimeError, match="collision"):
            canary.synthetic_user(Mock())
        create.assert_not_called()


def test_existing_synthetic_identity_is_reused():
    expected = user()
    with patch.object(canary.auth, "get_user", return_value=expected), \
            patch.object(canary.auth, "create_user") as create:
        assert canary.synthetic_user(Mock()) is expected
        create.assert_not_called()


def test_create_and_refresh_then_check_hosted_twice():
    app = SimpleNamespace(project_id=canary.PROJECT)
    post = Mock(side_effect=[{"idToken": "initial", "refreshToken": "refresh"},
                             {"id_token": "renewed", "user_id": canary.UID}])
    check = Mock()
    with patch.object(canary, "synthetic_user") as account, \
            patch.object(canary.auth, "create_custom_token", return_value=b"custom") as mint:
        canary.run_canary("key", app_factory=lambda: app, post=post, check=check)
    account.assert_called_once_with(app)
    mint.assert_called_once_with(canary.UID, app=app)
    assert [c.args for c in check.call_args_list] == [("initial", canary.UID), ("renewed", canary.UID)]
    assert post.call_args_list[1].kwargs == {"key": "key", "refresh_token": "refresh"}


def test_refresh_mismatch_fails_closed():
    app = SimpleNamespace(project_id=canary.PROJECT)
    post = Mock(side_effect=[{"idToken": "initial", "refreshToken": "refresh"},
                             {"id_token": "renewed", "user_id": "different"}])
    check = Mock()
    with patch.object(canary, "synthetic_user"), \
            patch.object(canary.auth, "create_custom_token", return_value=b"custom"):
        with pytest.raises(RuntimeError, match="mismatch"):
            canary.run_canary("key", app_factory=lambda: app, post=post, check=check)
    check.assert_called_once_with("initial", canary.UID)


def test_wrong_project_never_mints():
    with patch.object(canary.auth, "create_custom_token") as mint:
        with pytest.raises(RuntimeError, match="project"):
            canary.run_canary("key", app_factory=lambda: SimpleNamespace(project_id="wrong"))
        mint.assert_not_called()
