"""No real credentials, accounts, network requests or production writes."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock, patch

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


def test_create_reserved_user_only_when_absent():
    app = Mock()
    with patch.object(canary.auth, "get_user", side_effect=canary.auth.UserNotFoundError("missing")), \
            patch.object(canary.auth, "create_user", return_value=user()) as create:
        assert canary.synthetic_user(app).uid == canary.UID
    create.assert_called_once_with(uid=canary.UID, display_name=canary.LABEL, app=app)


def test_create_race_reuses_reserved_identity():
    app = Mock()
    with patch.object(canary.auth, "get_user",
                      side_effect=[canary.auth.UserNotFoundError("missing"), user()]), \
            patch.object(canary.auth, "create_user", side_effect=canary.auth.UidAlreadyExistsError("race", None, None)):
        assert canary.synthetic_user(app).uid == canary.UID


@pytest.mark.parametrize("credential,expected_url,expected_content_type", [
    ({"custom_token": "fake"}, "https://identitytoolkit.googleapis.com/v1/accounts:signInWithCustomToken",
     "application/json"),
    ({"refresh_token": "fake"}, "https://securetoken.googleapis.com/v1/token",
     "application/x-www-form-urlencoded"),
])
def test_provider_exchange_uses_fixed_https_and_bounded_response(credential, expected_url, expected_content_type):
    opener = MagicMock()
    response = opener.open.return_value.__enter__.return_value
    response.read.return_value = b'{"status": "synthetic"}'
    response.status = 200
    with patch.object(canary, "build_opener", return_value=opener) as build:
        assert canary.provider_post(key="fake", **credential) == {"status": "synthetic"}
    assert isinstance(build.call_args.args[0], canary.NoRedirect)
    request = opener.open.call_args.args[0]
    assert request.full_url == expected_url + "?key=fake"
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == expected_content_type
    response.read.assert_called_once_with(65537)


@pytest.mark.parametrize("status,body", [(302, b"{}"), (200, b"x" * 65537), (200, b"[]"), (200, b"{")])
def test_provider_rejects_bad_response(status, body):
    opener = MagicMock()
    response = opener.open.return_value.__enter__.return_value
    response.read.return_value = body
    response.status = status
    with patch.object(canary, "build_opener", return_value=opener):
        with pytest.raises(RuntimeError, match="exchange rejected"):
            canary.provider_post(key="fake", custom_token="fake")


def test_provider_rejects_missing_or_double_credential():
    with pytest.raises(RuntimeError, match="exactly one"):
        canary.provider_post(key="fake")
    with pytest.raises(RuntimeError, match="exactly one"):
        canary.provider_post(key="fake", custom_token="fake", refresh_token="fake")


def test_background_canary_with_sanitized_acceptance(caplog):
    with patch.dict(canary.os.environ, configuration(), clear=True), \
            patch.object(canary.asyncio, "sleep", new_callable=AsyncMock), \
            patch.object(canary.asyncio, "to_thread", new_callable=AsyncMock) as thread:
        asyncio.run(canary.run_configured_canary())
    thread.assert_awaited_once_with(canary.run_canary, configuration()["HOSTED_AUTH_CANARY_CLIENT_KEY"])
    assert "HOSTED_AUTH_CANARY_PASSED revision=" + "a" * 40 in caplog.text
    assert configuration()["HOSTED_AUTH_CANARY_CLIENT_KEY"] not in caplog.text


def test_background_canary_disabled_or_invalid(caplog):
    with patch.dict(canary.os.environ, {}, clear=True), \
            patch.object(canary.asyncio, "to_thread", new_callable=AsyncMock) as thread:
        asyncio.run(canary.run_configured_canary())
        thread.assert_not_called()
    with patch.dict(canary.os.environ, {"HOSTED_AUTH_CANARY_ENABLED": "true"}, clear=True):
        asyncio.run(canary.run_configured_canary())
    assert "HOSTED_AUTH_CANARY_FAILED" in caplog.text


def test_missing_token_cannot_trigger_hosted_check():
    app = SimpleNamespace(project_id=canary.PROJECT)
    check = Mock()
    with patch.object(canary, "synthetic_user"), \
            patch.object(canary.auth, "create_custom_token", return_value=b"custom"):
        with pytest.raises(RuntimeError, match="credentials missing"):
            canary.run_canary("key", app_factory=lambda: app, post=Mock(return_value={}), check=check)
    check.assert_not_called()
