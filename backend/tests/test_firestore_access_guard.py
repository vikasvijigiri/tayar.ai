import pytest

from app.firestore_backend import enforce_active_access, lifecycle_transition


@pytest.mark.parametrize("state", ["suspended", "recovery_review", "deletion_pending", "deleted", None, "unknown"])
def test_firestore_access_guard_fails_closed(state):
    data = {} if state is None else {"access_state": state}
    with pytest.raises(PermissionError):
        enforce_active_access(data)


def test_firestore_access_guard_allows_only_active():
    enforce_active_access({"access_state": "active"})


@pytest.mark.parametrize(
    ("action", "status", "state"),
    [("deletion", "pending", "deletion_pending"), ("recovery", "review", "recovery_review")],
)
def test_lifecycle_transition_locks_account_and_increments_version(action, status, state):
    assert lifecycle_transition(action, {"access_state": "active", "access_version": 4}) == (status, state, 5)


def test_lifecycle_transition_rejects_unknown_or_malformed_accounts():
    with pytest.raises(ValueError):
        lifecycle_transition("unknown", {"access_state": "active"})
    with pytest.raises(ValueError):
        lifecycle_transition("deletion", {"access_state": "active", "access_version": -1})
