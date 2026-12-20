from app.billing_catalog import ALLOWED_SUBSCRIPTIONS, SUBSCRIPTIONS


def test_confirmed_subscription_prices():
    monthly, yearly = SUBSCRIPTIONS
    assert (monthly.price_paise, monthly.months) == (9900, 1)
    assert (yearly.price_paise, yearly.months) == (79900, 12)
    assert monthly.price_paise * 12 - yearly.price_paise == 38900


def test_product_identifiers_unique():
    assert len(ALLOWED_SUBSCRIPTIONS) == len(SUBSCRIPTIONS)
