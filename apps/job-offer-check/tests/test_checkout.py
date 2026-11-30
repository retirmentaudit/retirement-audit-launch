"""Checkout rules. These tests do not call Stripe."""

import pytest

from checkout import (
    PRICE_SETUP_ERROR,
    PRODUCT,
    PriceNotConfigured,
    checkout_block_reason,
    fulfillment_decision,
    onetime_checkout_params,
)

NOW = "2026-11-30T00:00:00+00:00"


def _paid(user_id="user-1", email="a@example.com", session_id="cs_123", price="price_offer"):
    return {
        "id": session_id,
        "payment_status": "paid",
        "mode": "payment",
        "client_reference_id": user_id,
        "customer_email": email,
        "customer": "cus_123",
        "metadata": {
            "user_id": user_id,
            "product": PRODUCT,
            "price_id": price,
            "purchase": "one_time",
        },
    }


def test_every_state_can_check_out_once_requirements_are_met():
    for state in ("CA", "California", "IL", "TX", "NY"):
        assert checkout_block_reason(state=state, agreed_to_terms=True, price_id="price_offer", logged_in=True) is None
    assert checkout_block_reason(state="", agreed_to_terms=True, price_id="price_offer", logged_in=True) == "state_required"
    assert checkout_block_reason(state="TX", agreed_to_terms=False, price_id="price_offer", logged_in=True) == "terms_required"
    assert checkout_block_reason(state="TX", agreed_to_terms=True, price_id="", logged_in=True) == "price_missing"
    assert checkout_block_reason(state="TX", agreed_to_terms=True, price_id="price_offer", logged_in=False) == "login_required"


def test_product_and_secret_names_are_separate_from_other_apps():
    import checkout

    assert PRODUCT == "job_offer_check"
    assert checkout.PRICE_SECRET == "STRIPE_PRICE_ID_JOBOFFER"
    assert checkout.UNLOCK_TOKEN_SECRET == "JOBOFFER_UNLOCK_RECORD_TOKEN"
    assert checkout.PRICE_DOLLARS == 19


def test_checkout_is_one_time_and_names_the_secret_when_missing():
    params = onetime_checkout_params("user-1", "a@example.com", "price_offer", "https://offers.example/", state="TX")
    assert params["mode"] == "payment"
    assert params["line_items"] == [{"price": "price_offer", "quantity": 1}]
    assert params["success_url"] == "https://offers.example?checkout=success&session_id={CHECKOUT_SESSION_ID}"
    assert params["metadata"]["product"] == PRODUCT
    with pytest.raises(PriceNotConfigured, match="STRIPE_PRICE_ID_JOBOFFER"):
        onetime_checkout_params("user-1", "a@example.com", "", "https://offers.example", state="TX")
    assert "does not create Stripe products or prices" in PRICE_SETUP_ERROR


def test_fulfillment_writes_an_unlock_row_for_this_product_only():
    unlocked = fulfillment_decision(_paid(), "user-1", "a@example.com", None, NOW, "price_offer")
    assert unlocked["ok"] is True
    assert unlocked["reason"] == "unlocked"
    assert unlocked["update"]["product"] == PRODUCT
    assert unlocked["update"]["amount_cents"] == 1900
    assert "is_paid_user" not in unlocked["update"]

    again = fulfillment_decision(_paid(), "user-1", "a@example.com", unlocked["update"], NOW, "price_offer")
    assert again["reason"] == "already_unlocked"
    assert again["update"] is None

    other = _paid()
    other["metadata"]["product"] = "refinance_break_even"
    rejected = fulfillment_decision(other, "user-1", "a@example.com", None, NOW, "price_offer")
    assert rejected["reason"] == "product_mismatch"
