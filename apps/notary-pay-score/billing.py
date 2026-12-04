"""Future annual plan. This version does not charge anyone.

PLAN_PRICE_CENTS and PRICE_SECRET_NAME are the config hook for a later
~$29.99/yr plan. CHARGE_FLOW_ENABLED stays False until a Checkout flow is
intentionally built. start_annual_checkout always refuses, so flipping the
flag without replacing this function still cannot create a Stripe charge.
"""

PLAN_NAME = "Notary Payment Tracker annual"
PLAN_PRICE_CENTS = 2999
PLAN_INTERVAL = "year"
PLAN_PRICE_LABEL = "$29.99/yr"
CHARGE_FLOW_ENABLED = False
PRICE_SECRET_NAME = "STRIPE_PRICE_ID_NOTARYPAY"


class BillingDisabled(RuntimeError):
    """Raised instead of creating a Stripe Checkout Session."""


def plan_offer(price_id: str | None = None) -> dict:
    return {
        "name": PLAN_NAME,
        "price_cents": PLAN_PRICE_CENTS,
        "interval": PLAN_INTERVAL,
        "price_label": PLAN_PRICE_LABEL,
        "charge_flow_enabled": CHARGE_FLOW_ENABLED,
        "checkout_available": False,
        "price_id_configured": bool(price_id),
        "secret_name": PRICE_SECRET_NAME,
    }


def start_annual_checkout(*_args, **_kwargs):
    """Hook a future Checkout Session will replace. It never calls Stripe."""
    raise BillingDisabled(
        "The annual plan is not available. This version does not create a Stripe Checkout Session."
    )
