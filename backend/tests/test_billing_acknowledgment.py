from unittest.mock import MagicMock, patch

import pytest

from app.billing_acknowledgment import acknowledge_subscription
from app.play_billing import PublisherUnavailable, ReceiptRejected


@pytest.mark.parametrize("status", [200, 204, 400, 401, 409, 429, 503])
def test_provider_acknowledgment(status):
    with (
        patch("google.auth.default", return_value=(object(), None)),
        patch("google.auth.transport.requests.AuthorizedSession") as factory,
    ):
        session = factory.return_value.__enter__.return_value
        session.post.return_value = MagicMock(status_code=status)
        if status in (200, 204):
            acknowledge_subscription("token+1", "tayar_pro_monthly")
        else:
            with pytest.raises(PublisherUnavailable):
                acknowledge_subscription("token+1", "tayar_pro_monthly")
        args, kwargs = session.post.call_args
        assert args[0].endswith("/tokens/token%2B1:acknowledge")
        assert kwargs["allow_redirects"] is False
        assert kwargs["timeout"] == 8


@pytest.mark.parametrize(("token", "product"), [("", "valid"), ("abc", "../bad"), (None, "valid"), ("abc", None)])
def test_invalid_inputs(token, product):
    with pytest.raises(ReceiptRejected):
        acknowledge_subscription(token, product)
