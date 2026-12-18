"""Trusted provider observation policy; no client-facing payment endpoint."""
from datetime import datetime

from app.billing_access import receipt_allows_access


def reconciliation_action(receipt: dict, *, provider_state: str,
                          now: datetime) -> str:
    """Unknown or unavailable provider results never authorize a new grant."""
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
    if receipt.get("acknowledged") is False:
        return "acknowledgment_required"
    uid = receipt.get("owner")
    product = receipt.get("product_id")
    if not isinstance(uid, str) or not isinstance(product, str):
        return "quarantine"
    if receipt_allows_access(receipt, uid=uid, products=frozenset({product}), now=now):
        return "eligible"
    return "quarantine"
