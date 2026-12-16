import pytest

from app.firestore_backend import enforce_active_access


@pytest.mark.parametrize("state", ["suspended", "recovery_review", "deletion_pending", "deleted", None, "unknown"])
def test_firestore_access_guard_fails_closed(state):
    data = {} if state is None else {"access_state": state}
    with pytest.raises(PermissionError):
        enforce_active_access(data)


def test_firestore_access_guard_allows_only_active():
    enforce_active_access({"access_state": "active"})
