"""Exercise SDK initialization branches without credentials or network access."""
import pytest

from app import firebase_auth


@pytest.fixture(autouse=True)
def isolated_app_cache(monkeypatch):
    clear_cache = firebase_auth.get_firebase_app.cache_clear
    clear_cache()
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "test-project")
    monkeypatch.delenv("FIREBASE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("APP_ENVIRONMENT", raising=False)
    try:
        yield
    finally:
        clear_cache()


def test_reuses_existing_app(monkeypatch):
    existing = object()
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", lambda: existing)
    assert firebase_auth.get_firebase_app() is existing
    assert firebase_auth.get_firebase_app() is existing


def missing_app():
    raise ValueError("No default app")


@pytest.mark.parametrize("raw", ["{invalid", "[]", "null", "42"])
def test_invalid_credential_json(monkeypatch, raw):
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", missing_app)
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_JSON", raw)
    with pytest.raises(firebase_auth.FirebaseAuthConfigurationError) as exc:
        firebase_auth.get_firebase_app()
    assert "FIREBASE_SERVICE_ACCOUNT_JSON" in str(exc.value)
    assert raw not in str(exc.value)


@pytest.mark.parametrize("with_certificate", [False, True])
def test_initialization_modes_and_cache(monkeypatch, with_certificate):
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", missing_app)
    certificate = object()
    if with_certificate:
        monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_JSON", '{"project_id":"test-project"}')
        def create_certificate(info):
            assert info == {"project_id": "test-project"}
            return certificate
        monkeypatch.setattr(firebase_auth.credentials, "Certificate", create_certificate)
    else:
        def unexpected(info):
            pytest.fail("Certificate must not be constructed in ADC mode")
        monkeypatch.setattr(firebase_auth.credentials, "Certificate", unexpected)
    calls = []
    app = object()
    def initialize(credential, options):
        calls.append((credential, options))
        return app
    monkeypatch.setattr(firebase_auth.firebase_admin, "initialize_app", initialize)
    assert firebase_auth.get_firebase_app() is app
    assert firebase_auth.get_firebase_app() is app
    assert calls == [(certificate if with_certificate else None, {"projectId": "test-project"})]


def test_initialization_error_sanitized_and_not_cached(monkeypatch):
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", missing_app)
    calls = []
    def initialize(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("secret credential value")
    monkeypatch.setattr(firebase_auth.firebase_admin, "initialize_app", initialize)
    for _ in range(2):
        with pytest.raises(firebase_auth.FirebaseAuthConfigurationError) as exc:
            firebase_auth.get_firebase_app()
        assert "secret credential value" not in str(exc.value)
    assert len(calls) == 2


def test_non_dictionary_verified_claims_rejected(monkeypatch):
    monkeypatch.setattr(firebase_auth, "get_firebase_app", lambda: object())
    monkeypatch.setattr(firebase_auth.auth, "verify_id_token", lambda *a, **kw: [])
    with pytest.raises(firebase_auth.FirebaseTokenError):
        firebase_auth.verify_firebase_id_token("test-token")


@pytest.fixture
def isolated_staging(monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "test-project")
    monkeypatch.setenv("FIREBASE_STAGING_PROJECT_ID", "test-project")
    monkeypatch.setenv("FIREBASE_PRODUCTION_PROJECT_ID", "prod-project")
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_JSON", '{"type":"service_account","project_id":"test-project"}')
    for key in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST", "GOOGLE_APPLICATION_CREDENTIALS"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize("key,value", [
    ("FIREBASE_PROJECT_ID", "prod-project"),
    ("FIREBASE_STAGING_PROJECT_ID", "prod-project"),
    ("FIREBASE_PRODUCTION_PROJECT_ID", "test-project"),
    ("FIREBASE_PRODUCTION_PROJECT_ID", ""),
    ("FIREBASE_SERVICE_ACCOUNT_JSON", '{"project_id":"prod-project","type":"service_account"}'),
    ("FIREBASE_SERVICE_ACCOUNT_JSON", "{}"),
    ("FIREBASE_SERVICE_ACCOUNT_JSON", "invalid json"),
    ("FIREBASE_SERVICE_ACCOUNT_JSON", ""),
    ("FIRESTORE_EMULATOR_HOST", "localhost:8080"),
    ("FIREBASE_AUTH_EMULATOR_HOST", "localhost:9099"),
    ("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/other-account.json"),
])
def test_staging_rejects_bad_isolation_before_sdk_access(monkeypatch, isolated_staging, key, value):
    monkeypatch.setenv(key, value)
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", lambda: pytest.fail("Unsafe SDK access"))
    with pytest.raises(firebase_auth.FirebaseAuthConfigurationError):
        firebase_auth.get_firebase_app()


def test_staging_refuses_existing_app_for_different_project(monkeypatch, isolated_staging):
    class WrongApp:
        project_id = "prod-project"
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", lambda: WrongApp())
    with pytest.raises(firebase_auth.FirebaseAuthConfigurationError, match="Existing Firebase application"):
        firebase_auth.get_firebase_app()


def test_staging_reuses_project_matched_app(monkeypatch, isolated_staging):
    class QaApp:
        project_id = "test-project"
    app = QaApp()
    monkeypatch.setattr(firebase_auth.firebase_admin, "get_app", lambda: app)
    assert firebase_auth.get_firebase_app() is app
