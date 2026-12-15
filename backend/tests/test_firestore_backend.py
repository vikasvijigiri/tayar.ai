import pytest

from app import firestore_backend


def test_firestore_backend_is_the_only_runtime_backend(monkeypatch):
    monkeypatch.delenv("DATA_BACKEND", raising=False)
    assert firestore_backend.is_enabled() is True
    with pytest.raises(firestore_backend.FirestoreConfigurationError):
        firestore_backend.get_firestore_client()


def test_firestore_backend_requires_firebase_configuration(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "firestore")
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    with pytest.raises(firestore_backend.FirestoreConfigurationError):
        firestore_backend.get_firestore_client()
