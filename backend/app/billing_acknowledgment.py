"""Provider acknowledgment transport. Call only after durable fulfillment."""
from urllib.parse import quote

from app.play_billing import (
    PACKAGE_NAME,
    PRODUCT_PATTERN,
    PUBLISHER_SCOPE,
    TOKEN_PATTERN,
    PublisherUnavailable,
    ReceiptRejected,
)


def acknowledge_subscription(token: str, product: str) -> None:
    """A successful response is not itself an entitlement grant."""
    if (not isinstance(token, str) or not isinstance(product, str)
            or not TOKEN_PATTERN.fullmatch(token) or not PRODUCT_PATTERN.fullmatch(product)):
        raise ReceiptRejected("Invalid acknowledgment inputs")
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    url = (
        "https://androidpublisher.googleapis.com/androidpublisher/v3/applications/"
        + PACKAGE_NAME + "/purchases/subscriptions/" + quote(product, safe="")
        + "/tokens/" + quote(token, safe="") + ":acknowledge"
    )
    try:
        credentials, _ = google.auth.default(scopes=[PUBLISHER_SCOPE])
        with AuthorizedSession(credentials, max_refresh_attempts=1, refresh_timeout=8) as session:
            response = session.post(url, json={}, timeout=8, max_allowed_time=18,
                                    allow_redirects=False)
            if response.status_code not in (200, 204):
                raise PublisherUnavailable("Acknowledgment requires reconciliation")
    except Exception:
        raise PublisherUnavailable("Acknowledgment requires reconciliation") from None
