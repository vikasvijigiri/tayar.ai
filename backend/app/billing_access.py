"""Fail-closed entitlement policy; not wired into production access."""
from datetime import datetime


def receipt_allows_access(receipt: object, *, uid: str,
                          products: frozenset[str], now: datetime) -> bool:
    """Only acknowledged, current, owner-bound, non-revoked receipts qualify."""
    if (not isinstance(receipt, dict) or not isinstance(uid, str) or not uid
            or not isinstance(now, datetime) or now.utcoffset() is None):
        return False
    expiry = receipt.get("expires_at")
    observed = receipt.get("observed_at")
    product = receipt.get("product_id")
    return (
        receipt.get("owner") == uid
        and isinstance(product, str)
        and product in products
        and receipt.get("acknowledged") is True
        and receipt.get("revoked") is False
        and isinstance(expiry, datetime)
        and expiry.utcoffset() is not None
        and isinstance(observed, datetime)
        and observed.utcoffset() is not None
        and observed <= now < expiry
    )
