from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from app.play_billing import (
    PublisherUnavailable,
    ReceiptRejected,
    fetch_subscription,
    obfuscated_account_id,
    validate_subscription,
)

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
KEY = b"x" * 32
ACCOUNT = obfuscated_account_id("learner-one", KEY)


def receipt():
    return {"subscriptionState": "SUBSCRIPTION_STATE_ACTIVE",
            "externalAccountIdentifiers": {"obfuscatedExternalAccountId": ACCOUNT},
            "lineItems": [{"productId": "pro.monthly", "expiryTime": (NOW + timedelta(days=30)).isoformat()}],
            "acknowledgementState": "ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED"}


def verify(payload, token="test-receipt"):
    return validate_subscription(payload, token=token, expected_account=ACCOUNT,
                                 allowed_products=frozenset({"pro.monthly"}), now=NOW)


def test_verified_subscription_is_account_bound_and_does_not_expose_token():
    result = verify(receipt())
    assert result.product_id == "pro.monthly"
    assert result.acknowledged
    assert result.expires_at > NOW
    assert len(result.token_fingerprint) == 64
    assert "test-receipt" not in repr(result)
    assert ACCOUNT != obfuscated_account_id("learner-two", KEY)


@pytest.mark.parametrize("state", ["SUBSCRIPTION_STATE_EXPIRED", "SUBSCRIPTION_STATE_PENDING",
                                    "SUBSCRIPTION_STATE_ON_HOLD", "SUBSCRIPTION_STATE_PAUSED", [], None])
def test_ineligible_states_fail_closed(state):
    payload = receipt()
    payload["subscriptionState"] = state
    with pytest.raises(ReceiptRejected):
        verify(payload)


@pytest.mark.parametrize("field,value", [
    ("externalAccountIdentifiers", {}),
    ("externalAccountIdentifiers", {"obfuscatedExternalAccountId": "different"}),
    ("externalAccountIdentifiers", {"obfuscatedExternalAccountId": "é"}),
    ("lineItems", []), ("lineItems", [{}]),
    ("lineItems", [{"productId": [], "expiryTime": "bad"}]),
    ("lineItems", [{"productId": "pro.monthly", "expiryTime": NOW.isoformat()}]),
    ("acknowledgementState", "UNKNOWN"), ("testPurchase", {}),
])
def test_malformed_wrong_owner_expired_and_test_receipts_are_rejected(field, value):
    payload = receipt()
    payload[field] = value
    with pytest.raises(ReceiptRejected):
        verify(payload)


def test_pending_acknowledgment_is_not_falsely_reported_as_acknowledged():
    payload = receipt()
    payload["acknowledgementState"] = "ACKNOWLEDGEMENT_STATE_PENDING"
    assert verify(payload).acknowledged is False


def test_publisher_client_uses_scoped_credentials_and_fixed_host(monkeypatch):
    import google.auth
    from google.auth.transport import requests

    credentials = object()
    default = MagicMock(return_value=(credentials, "project"))
    monkeypatch.setattr(google.auth, "default", default)
    session = MagicMock()
    session.__enter__.return_value = session
    session.get.return_value.status_code = 200
    session.get.return_value.json.return_value = receipt()
    factory = MagicMock(return_value=session)
    monkeypatch.setattr(requests, "AuthorizedSession", factory)
    assert fetch_subscription("receipt/with+characters") == receipt()
    assert default.call_args.kwargs["scopes"] == ["https://www.googleapis.com/auth/androidpublisher"]
    assert session.get.call_args.args[0].endswith("/receipt%2Fwith%2Bcharacters")
    assert session.get.call_args.kwargs["allow_redirects"] is False
    session.get.side_effect = RuntimeError("private-receipt")
    with pytest.raises(PublisherUnavailable) as exc:
        fetch_subscription("private-receipt")
    assert "private-receipt" not in str(exc.value)


@pytest.mark.parametrize("token", [None, 123, "", "bad token"])
def test_malformed_token_rejected_before_provider_call(token):
    with pytest.raises(ReceiptRejected):
        verify(receipt(), token)
    with pytest.raises(ReceiptRejected):
        fetch_subscription(token)


@pytest.mark.parametrize("override", [
    {"expected_account": None}, {"expected_account": "é"},
    {"expected_account": "a" * 63}, {"allowed_products": ["pro.monthly"]},
    {"allowed_products": frozenset({None})}, {"now": None},
    {"now": NOW.replace(tzinfo=None)},
])
def test_malformed_verification_context_fails_closed(override):
    params = {"token": "test-receipt", "expected_account": ACCOUNT,
              "allowed_products": frozenset({"pro.monthly"}), "now": NOW}
    with pytest.raises(ReceiptRejected):
        validate_subscription(receipt(), **{**params, **override})
