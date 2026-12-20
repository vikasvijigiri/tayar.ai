from datetime import datetime, timedelta, timezone

import pytest

from app.billing_access import receipt_allows_access

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
PRODUCTS = frozenset({"premium"})


def valid():
    return {"owner": "u1", "product_id": "premium", "acknowledged": True,
            "revoked": False, "observed_at": NOW,
            "expires_at": NOW + timedelta(days=1)}


def test_current_acknowledged_receipt():
    assert receipt_allows_access(valid(), uid="u1", products=PRODUCTS, now=NOW)


@pytest.mark.parametrize(("key", "value"), [
    ("owner", "u2"), ("product_id", []), ("product_id", "unknown"),
    ("acknowledged", False), ("acknowledged", 1), ("revoked", True),
    ("revoked", None), ("expires_at", NOW), ("expires_at", "tomorrow"),
    ("expires_at", NOW.replace(tzinfo=None)),
    ("observed_at", NOW + timedelta(seconds=1)), ("observed_at", None),
])
def test_invalid_receipt_denied(key, value):
    assert not receipt_allows_access({**valid(), key: value}, uid="u1",
                                     products=PRODUCTS, now=NOW)


@pytest.mark.parametrize("receipt", [None, [], {}, "receipt"])
def test_missing_or_malformed_receipt(receipt):
    assert not receipt_allows_access(receipt, uid="u1", products=PRODUCTS, now=NOW)


def test_naive_clock_denied():
    assert not receipt_allows_access(valid(), uid="u1", products=PRODUCTS,
                                     now=NOW.replace(tzinfo=None))


def test_malformed_clock_and_owner_denied():
    assert not receipt_allows_access(valid(), uid=1, products=PRODUCTS, now=NOW)
    assert not receipt_allows_access(valid(), uid="u1", products=PRODUCTS, now=None)
