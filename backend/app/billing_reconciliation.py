"""Trusted provider observation policy; no client-facing payment endpoint."""
from datetime import datetime

from app.billing_access import receipt_allows_access


def reconciliation_action(receipt: object, *, provider_state: str,
                          products: frozenset[str], now: datetime) -> str:
    """Unknown or unavailable provider results never authorize a new grant."""
    if not isinstance(receipt, dict) or not isinstance(now, datetime) or now.utcoffset() is None:
        return "quarantine"
    if receipt.get("revoked") is True:
        return "revoked"
    if provider_state == "confirmed_revoked":
        return "revoke"
    if provider_state != "verified":
        return "retry"
    expiry = receipt.get("expires_at")
    if (not isinstance(expiry, datetime) or expiry.utcoffset() is None
            or now.utcoffset() is None):
        return "quarantine"
    if expiry <= now:
        return "expired"
    uid = receipt.get("owner")
    product = receipt.get("product_id")
    if not isinstance(uid, str) or not uid or not isinstance(product, str) or product not in products:
        return "quarantine"
    if receipt.get("acknowledged") is False:
        return "acknowledgment_required"
    if receipt_allows_access(receipt, uid=uid, products=products, now=now):
        return "eligible"
    return "quarantine"
