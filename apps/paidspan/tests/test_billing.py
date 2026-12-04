"""The annual plan is a config hook. This version never starts a charge."""

from pathlib import Path

import pytest

from billing import (
    CHARGE_FLOW_ENABLED,
    PLAN_PRICE_CENTS,
    PRICE_SECRET_NAME,
    BillingDisabled,
    plan_offer,
    start_annual_checkout,
)

APP = Path(__file__).resolve().parents[1]


def test_plan_is_priced_and_checkout_is_unavailable():
    assert PLAN_PRICE_CENTS == 199
    assert CHARGE_FLOW_ENABLED is False
    offer = plan_offer(None)
    assert offer["price_label"] == "$1.99/yr"
    assert offer["price_cents"] == 199
    assert offer["interval"] == "year"
    assert offer["checkout_available"] is False
    assert offer["secret_name"] == PRICE_SECRET_NAME
    configured = plan_offer("price_example")
    assert configured["price_id_configured"] is True
    assert configured["checkout_available"] is False


def test_start_checkout_always_refuses():
    with pytest.raises(BillingDisabled):
        start_annual_checkout(price_id="price_example", user_id="user-1")


def test_the_app_does_not_call_stripe():
    chunks = []
    for path in APP.rglob("*.py"):
        if "tests" in path.parts:
            continue
        chunks.append(path.read_text(encoding="utf-8"))
    text = "\n".join(chunks)
    assert "stripe.checkout" not in text
    assert "Session.create" not in text
    assert "import stripe" not in text
    assert "sk_live_" not in text
    assert "service_role" not in text
