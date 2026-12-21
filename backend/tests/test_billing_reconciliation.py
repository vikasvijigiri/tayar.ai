from datetime import datetime, timedelta, timezone

import pytest

from app.billing_reconciliation import reconciliation_action

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)


@pytest.mark.parametrize(("state", "changes", "expected"), [
    ("verified", {}, "eligible"),
    ("unavailable", {}, "retry"),
    ("unknown", {}, "retry"),
    ("confirmed_revoked", {}, "revoke"),
    ("verified", {"revoked": True}, "revoked"),
    ("verified", {"expires_at": NOW}, "expired"),
    ("verified", {"expires_at": None}, "quarantine"),
    ("verified", {"acknowledged": False}, "acknowledgment_required"),
    ("verified", {"acknowledged": None}, "quarantine"),
    ("verified", {"owner": None}, "quarantine"),
    ("verified", {"product_id": "unapproved"}, "quarantine"),
    ("verified", {"product_id": "unapproved", "acknowledged": False}, "quarantine"),
    ("verified", {"observed_at": NOW + timedelta(days=1)}, "quarantine"),
])
def test_reconciliation(state, changes, expected):
    receipt = {"owner": "u1", "product_id": "premium", "acknowledged": True,
               "revoked": False, "observed_at": NOW,
               "expires_at": NOW + timedelta(days=1), **changes}
    assert reconciliation_action(receipt, provider_state=state, products=frozenset({"premium"}), now=NOW) == expected


def test_malformed_receipt_quarantined():
    assert reconciliation_action(None, provider_state="verified", products=frozenset({"premium"}), now=NOW) == "quarantine"
