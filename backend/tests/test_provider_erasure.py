import httpx
import pytest

from app import provider_erasure


@pytest.mark.parametrize("enabled,emulator,provider,expected", [
    ("false", "localhost:9099", "firebase", False),
    ("true", "", "firebase", False),
    ("true", "localhost:9099", "supabase", False),
    ("true", "localhost:9099", "firebase", True),
])
def test_isolated_erasure(monkeypatch, enabled, emulator, provider, expected):
    monkeypatch.setenv("ISOLATED_PROVIDER_ERASURE_ENABLED", enabled)
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", emulator)
    calls = []
    monkeypatch.setattr(provider_erasure, "get_firebase_app", lambda: object())
    monkeypatch.setattr(provider_erasure.auth, "delete_user", lambda subject, **kw: calls.append(subject))
    with httpx.Client() as client:
        result = provider_erasure.erase_provider_accounts([{"provider": provider, "subject": "fixture"}], client, "", "")
    assert result is expected
    assert calls == (["fixture"] if expected else [])
