"""Read-only Razorpay catalog preflight; no payment creation or fulfillment."""
from __future__ import annotations

import re

import httpx

from app.billing_catalog import SUBSCRIPTIONS

PLAN_ID = re.compile(r"plan_[A-Za-z0-9]{1,64}")
KEY_ID = re.compile(r"rzp_(test|live)_[A-Za-z0-9]{1,128}")


class CatalogRejected(ValueError):
    """Configured catalog is inconsistent with the approved subscription."""


class CatalogUnavailable(RuntimeError):
    """Provider catalog could not be verified safely."""


def validate_plan(payload: object, *, plan_id: str, product_id: str) -> None:
    """Check the provider plan against the server-owned INR price and interval."""
    plan = next((item for item in SUBSCRIPTIONS if item.product_id == product_id), None)
    if (plan is None or not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id)
            or not isinstance(payload, dict)):
        raise CatalogRejected("Unknown plan")
    item = payload.get("item")
    period = "monthly" if plan.months == 1 else "yearly"
    if (payload.get("id") != plan_id or payload.get("entity") != "plan"
            or payload.get("period") != period or type(payload.get("interval")) is not int
            or payload["interval"] != 1 or not isinstance(item, dict)
            or item.get("currency") != "INR" or type(item.get("amount")) is not int
            or item["amount"] != plan.price_paise):
        raise CatalogRejected("Provider plan does not match approved pricing")


def fetch_plan(plan_id: str, *, mode: str, key_id: str, secret: str) -> object:
    """Use a fixed HTTPS origin with mode-scoped keys; never log provider responses."""
    key = KEY_ID.fullmatch(key_id) if isinstance(key_id, str) else None
    if (not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id)
            or mode not in ("test", "live") or key is None or key.group(1) != mode
            or not isinstance(secret, str) or not secret or not secret.isascii()
            or any(character.isspace() for character in secret)):
        raise CatalogRejected("Invalid provider configuration")
    try:
        with httpx.Client(timeout=8, follow_redirects=False, trust_env=False) as client:
            with client.stream("GET", "https://api.razorpay.com/v1/plans/" + plan_id,
                               auth=(key_id, secret), headers={"Accept": "application/json"}) as response:
                if response.status_code != 200:
                    raise CatalogUnavailable("Provider catalog unavailable")
                data = bytearray()
                for block in response.iter_bytes(chunk_size=4096):
                    data.extend(block)
                    if len(data) > 65536:
                        raise CatalogUnavailable("Provider catalog response too large")
                import json
                return json.loads(data)
    except Exception:
        raise CatalogUnavailable("Provider catalog unavailable") from None
