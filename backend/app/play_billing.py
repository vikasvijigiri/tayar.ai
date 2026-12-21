"""Google Play receipt verification boundary, not a checkout or entitlement writer.

The native app must not launch purchases until fulfillment, acknowledgment and
revocation are implemented. This module is testable without a Google account.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote

PACKAGE_NAME = "ai.tayar.adaptive"
PUBLISHER_SCOPE = "https://www.googleapis.com/auth/androidpublisher"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9._~+/=-]{1,4096}")
PRODUCT_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{0,149}")
ACCESS_STATES = frozenset({
    "SUBSCRIPTION_STATE_ACTIVE", "SUBSCRIPTION_STATE_IN_GRACE_PERIOD",
    "SUBSCRIPTION_STATE_CANCELED",
})


class ReceiptRejected(ValueError):
    """A receipt is not eligible for this account or configured product."""


class PublisherUnavailable(RuntimeError):
    """The verification service did not provide a trustworthy result."""


@dataclass(frozen=True)
class VerifiedSubscription:
    product_id: str
    expires_at: datetime
    acknowledged: bool
    token_fingerprint: str


def obfuscated_account_id(uid: str, key: bytes) -> str:
    if not isinstance(uid, str) or not uid or not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("Billing account binding requires a strong server key")
    return hmac.new(key, uid.encode("utf-8"), hashlib.sha256).hexdigest()


def validate_subscription(payload: object, *, token: str, expected_account: str,
                          allowed_products: frozenset[str], now: datetime) -> VerifiedSubscription:
    """Accept only eligible, non-test, single-product subscriptions owned by the caller."""
    if (not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token)
            or not isinstance(expected_account, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_account)
            or not isinstance(allowed_products, frozenset) or not allowed_products
            or any(not isinstance(p, str) or not PRODUCT_PATTERN.fullmatch(p) for p in allowed_products)
            or not isinstance(now, datetime) or now.utcoffset() is None):
        raise ReceiptRejected("Invalid verification inputs")
    if not isinstance(payload, dict) or "testPurchase" in payload:
        raise ReceiptRejected("Purchase unavailable for production access")
    state = payload.get("subscriptionState")
    if not isinstance(state, str) or state not in ACCESS_STATES:
        raise ReceiptRejected("Subscription is not eligible")
    account = payload.get("externalAccountIdentifiers")
    external = account.get("obfuscatedExternalAccountId") if isinstance(account, dict) else None
    if not isinstance(external, str) or not external.isascii() or not hmac.compare_digest(external, expected_account):
        raise ReceiptRejected("Purchase account does not match")
    items = payload.get("lineItems")
    if not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        raise ReceiptRejected("Unsupported purchase contents")
    item = items[0]
    product = item.get("productId")
    if not isinstance(product, str) or product not in allowed_products:
        raise ReceiptRejected("Unrecognized subscription product")
    try:
        expiry = datetime.fromisoformat(item["expiryTime"].replace("Z", "+00:00"))
        if expiry.tzinfo is None or expiry <= now:
            raise ValueError("Expired")
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise ReceiptRejected("Invalid or expired subscription") from exc
    ack = payload.get("acknowledgementState")
    if ack not in ("ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED", "ACKNOWLEDGEMENT_STATE_PENDING"):
        raise ReceiptRejected("Unknown purchase acknowledgment state")
    return VerifiedSubscription(product, expiry.astimezone(timezone.utc),
                                ack == "ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED",
                                hashlib.sha256(token.encode("ascii")).hexdigest())


def fetch_subscription(token: str) -> object:
    """Read the authoritative Google Publisher API using scoped ADC.

    Caller must use a dedicated, least-privilege Play service identity. Never
    expose the token in responses, logs, metrics or persistent storage.
    """
    if not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token):
        raise ReceiptRejected("Invalid purchase token")
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    url = ("https://androidpublisher.googleapis.com/androidpublisher/v3/applications/"
           + PACKAGE_NAME + "/purchases/subscriptionsv2/tokens/" + quote(token, safe=""))
    try:
        credentials, _ = google.auth.default(scopes=[PUBLISHER_SCOPE])
        with AuthorizedSession(credentials, max_refresh_attempts=1, refresh_timeout=8) as session:
            response = session.get(url, timeout=8, max_allowed_time=18, allow_redirects=False)
            if response.status_code in (400, 404, 410):
                raise ReceiptRejected("Purchase not found")
            if response.status_code != 200:
                raise PublisherUnavailable("Purchase verification unavailable")
            return response.json()
    except (ReceiptRejected, PublisherUnavailable):
        raise
    except Exception:
        # Provider exception messages may contain the full token-bearing URL.
        raise PublisherUnavailable("Purchase verification unavailable") from None
