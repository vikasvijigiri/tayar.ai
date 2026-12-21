"""Regression coverage for bounded Firestore contention retries."""
from unittest.mock import Mock, patch

import pytest
from google.api_core.exceptions import Aborted, DeadlineExceeded

from app.billing_ledger import ReceiptConflict, _commit_with_contention_retry


def exhausted():
    try:
        raise Aborted("contention")
    except Aborted as exc:
        try:
            raise ValueError("SDK exhausted") from exc
        except ValueError as wrapped:
            return wrapped


def test_fresh_transaction_after_confirmed_abort():
    db = Mock()
    db.transaction.side_effect = ["first", "second", "third"]
    operation = Mock(side_effect=[exhausted(), Aborted("conflict"), {"status": "recorded"}])
    with patch("app.billing_ledger.time.sleep") as sleep:
        assert _commit_with_contention_retry(db, operation) == {"status": "recorded"}
    assert db.transaction.call_count == 3
    assert [call.args[0] for call in operation.call_args_list] == ["first", "second", "third"]
    assert sleep.call_count == 2


@pytest.mark.parametrize("error", [ReceiptConflict("owner"), ValueError("invalid"),
                                   DeadlineExceeded("uncertain commit")])
def test_does_not_retry_non_aborted_errors(error):
    db = Mock()
    operation = Mock(side_effect=error)
    with patch("app.billing_ledger.time.sleep") as sleep, pytest.raises(type(error)):
        _commit_with_contention_retry(db, operation)
    assert db.transaction.call_count == 1
    sleep.assert_not_called()


def test_retries_are_bounded():
    db = Mock()
    operation = Mock(side_effect=exhausted())
    with patch("app.billing_ledger.time.sleep") as sleep, pytest.raises(ValueError):
        _commit_with_contention_retry(db, operation)
    assert db.transaction.call_count == 3
    assert sleep.call_count == 2
