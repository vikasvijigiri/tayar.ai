import pytest

from app import deletion_worker


@pytest.mark.parametrize("identities", [[], [{"provider":"supabase","subject":"x"}], [{"provider":"firebase","subject":""}], [None]])
def test_unsupported_identity_fails_closed(monkeypatch, identities):
    def unexpected():
        pytest.fail("provider must not be called")
    monkeypatch.setattr(deletion_worker,"get_firebase_app",unexpected)
    assert deletion_worker.revoke_identities(identities) is False


@pytest.mark.parametrize("fail", [False, True])
def test_revocation(monkeypatch, fail):
    app = object()
    calls = []
    monkeypatch.setattr(deletion_worker,"get_firebase_app",lambda: app)
    def revoke(subject, *, app):
        calls.append((subject,app))
        if fail:
            raise RuntimeError("private provider failure")
    monkeypatch.setattr(deletion_worker.auth,"revoke_refresh_tokens",revoke)
    assert deletion_worker.revoke_identities([{"provider":"firebase","subject":"fixture"}]) is (not fail)
    assert calls == [("fixture",app)]
