import pytest

from app import firestore_backend


def test_firestore_backend_is_opt_in(monkeypatch):
    monkeypatch.delenv("DATA_BACKEND", raising=False)
    assert firestore_backend.is_enabled() is False
    with pytest.raises(firestore_backend.FirestoreConfigurationError):
        firestore_backend.get_firestore_client()


def test_firestore_backend_requires_firebase_configuration(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "firestore")
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    with pytest.raises(firestore_backend.FirestoreConfigurationError):
        firestore_backend.get_firestore_client()
