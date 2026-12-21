"""Razorpay catalog tests use only a local HTTP transport double."""
import httpx
import pytest

from app.razorpay_catalog import CatalogRejected, CatalogUnavailable, fetch_plan, validate_plan


def payload(period="monthly", amount=9900):
    return {"id": "plan_123", "entity": "plan", "period": period,
            "interval": 1, "item": {"currency": "INR", "amount": amount}}


@pytest.mark.parametrize("product,period,amount", [
    ("tayar_pro_monthly", "monthly", 9900), ("tayar_pro_yearly", "yearly", 79900),
])
def test_catalog_exact_match(product, period, amount):
    validate_plan(payload(period, amount), plan_id="plan_123", product_id=product)


@pytest.mark.parametrize("changes", [
    {"id": "plan_other"}, {"entity": "payment"}, {"period": "yearly"}, {"interval": True},
    {"interval": 2}, {"item": {"currency": "USD", "amount": 9900}},
    {"item": {"currency": "INR", "amount": 99}}, {"item": None},
    {"item": {"currency": "INR", "amount": "9900"}},
])
def test_catalog_rejects_mismatched_terms(changes):
    with pytest.raises(CatalogRejected):
        validate_plan({**payload(), **changes}, plan_id="plan_123", product_id="tayar_pro_monthly")


def test_catalog_rejects_unknown_product():
    with pytest.raises(CatalogRejected):
        validate_plan(payload(), plan_id="plan_123", product_id="unknown")


def setup_transport(monkeypatch, response):
    actual_client = httpx.Client
    calls = []

    def handle(request):
        calls.append(request)
        return response

    def client(**kwargs):
        assert kwargs["follow_redirects"] is False
        assert kwargs["trust_env"] is False
        return actual_client(transport=httpx.MockTransport(handle), **kwargs)

    monkeypatch.setattr("app.razorpay_catalog.httpx.Client", client)
    return calls


def test_fetch_plan_uses_fixed_url_and_mode(monkeypatch):
    calls = setup_transport(monkeypatch, httpx.Response(200, json=payload()))
    assert fetch_plan("plan_123", mode="test", key_id="rzp_test_key", secret="synthetic") == payload()
    assert len(calls) == 1
    assert str(calls[0].url) == "https://api.razorpay.com/v1/plans/plan_123"
    assert calls[0].method == "GET"
    assert calls[0].headers["authorization"].startswith("Basic ")
    with pytest.raises(CatalogRejected):
        fetch_plan("plan_123", mode="live", key_id="rzp_test_key", secret="synthetic")
    assert len(calls) == 1


@pytest.mark.parametrize("response", [
    httpx.Response(302, headers={"Location": "https://example.invalid"}),
    httpx.Response(500), httpx.Response(200, content=b"x" * 65537),
    httpx.Response(200, content=b"invalid json"),
])
def test_fetch_plan_fails_closed(monkeypatch, response):
    calls = setup_transport(monkeypatch, response)
    with pytest.raises(CatalogUnavailable, match="unavailable"):
        fetch_plan("plan_123", mode="test", key_id="rzp_test_key", secret="synthetic")
    assert len(calls) == 1
