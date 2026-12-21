"""Server-owned proposed Play product mapping; never enables checkout."""
from dataclasses import dataclass


@dataclass(frozen=True)
class SubscriptionPlan:
    product_id: str
    price_paise: int
    months: int


SUBSCRIPTIONS = (
    SubscriptionPlan("tayar_pro_monthly", 9900, 1),
    SubscriptionPlan("tayar_pro_yearly", 79900, 12),
)
ALLOWED_SUBSCRIPTIONS = frozenset(plan.product_id for plan in SUBSCRIPTIONS)
