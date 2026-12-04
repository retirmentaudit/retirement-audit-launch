"""Checkout rules. These tests do not call Stripe."""

from pathlib import Path

import pytest

from checkout import (
    PRICE_CENTS,
    PRICE_LABEL,
    PRICE_SETUP_ERROR,
    PRODUCT,
    PriceNotConfigured,
    checkout_block_reason,
    fulfillment_decision,
    onetime_checkout_params,
)

NOW = "2026-12-01T00:00:00+00:00"


def _paid(user_id="user-1", email="a@example.com", session_id="cs_test_paid", price="price_who"):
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
        "line_items": {"data": [{"price": {"id": price}}]},
    }


def test_product_and_secret_names_are_separate_from_the_other_apps():
    import checkout

    assert PRODUCT == "whodunit_night"
    assert checkout.PRICE_SECRET == "WHODUNIT_STRIPE_PRICE_ID"
    assert checkout.PRODUCT_DESCRIPTION == "AI-assisted printable party game kits"
    assert checkout.STATEMENT_DESCRIPTOR == "PARTY GAME KITS"
    for banned in ("naughty", "spicy", "nsfw", "adult"):
        assert banned not in checkout.PRODUCT_DESCRIPTION.lower()
        assert banned not in checkout.STATEMENT_DESCRIPTOR.lower()
    assert checkout.UNLOCK_TOKEN_SECRET == "WHODUNIT_UNLOCK_RECORD_TOKEN"
    assert PRICE_CENTS == 199
    assert PRICE_LABEL == "1.99"


def test_checkout_stays_closed_until_the_host_attests_and_the_price_is_set():
    ok = dict(agreed_to_terms=True, price_id="price_who", logged_in=True, host_attested=True, guests_attested=True, warning_acked=True, tone="adult")
    assert checkout_block_reason(**ok) is None
    assert checkout_block_reason(**{**ok, "tone": "tamer", "warning_acked": False}) is None
    assert checkout_block_reason(**{**ok, "host_attested": False}) == "attestation_required"
    assert checkout_block_reason(**{**ok, "guests_attested": False}) == "attestation_required"
    assert checkout_block_reason(**{**ok, "warning_acked": False}) == "warning_required"
    assert checkout_block_reason(**{**ok, "agreed_to_terms": False}) == "terms_required"
    assert checkout_block_reason(**{**ok, "price_id": ""}) == "price_missing"
    assert checkout_block_reason(**{**ok, "logged_in": False}) == "login_required"


def test_checkout_is_one_time_and_names_the_secret_when_missing():
    params = onetime_checkout_params("user-1", "a@example.com", "price_who", "http://localhost:8501/")
    assert params["mode"] == "payment"
    assert params["line_items"] == [{"price": "price_who", "quantity": 1}]
    assert params["success_url"] == "http://localhost:8501?checkout=success&session_id={CHECKOUT_SESSION_ID}"
    assert "{CHECKOUT_SESSION_ID}" in params["success_url"]
    assert params["metadata"]["product"] == PRODUCT
    assert params["metadata"]["description"] == "AI-assisted printable party game kits"
    assert params["payment_intent_data"]["statement_descriptor_suffix"] == "PARTY GAME KITS"
    assert "payment_method_types" not in params
    with pytest.raises(PriceNotConfigured, match="WHODUNIT_STRIPE_PRICE_ID"):
        onetime_checkout_params("user-1", "a@example.com", "", "http://localhost:8501")
    assert "does not create Stripe products or prices" in PRICE_SETUP_ERROR


def test_fulfillment_writes_an_unlock_row_for_this_product_only():
    unlocked = fulfillment_decision(_paid(), "user-1", "a@example.com", None, NOW, "price_who")
    assert unlocked["ok"] is True
    assert unlocked["reason"] == "unlocked"
    assert unlocked["update"]["product"] == PRODUCT
    assert unlocked["update"]["amount_cents"] == PRICE_CENTS == 199
    assert "is_paid_user" not in unlocked["update"]

    again = fulfillment_decision(_paid(), "user-1", "a@example.com", unlocked["update"], NOW, "price_who")
    assert again["reason"] == "already_unlocked"

    loan = _paid()
    loan["metadata"] = {**loan["metadata"], "product": "loan_plan_audit"}
    assert fulfillment_decision(loan, "user-1", "a@example.com", None, NOW, "price_who")["reason"] == "product_mismatch"

    retirement = _paid()
    retirement["metadata"] = {"user_id": "user-1", "product": "retirement_audit"}
    assert fulfillment_decision(retirement, "user-1", "a@example.com", None, NOW, "price_who")["reason"] == "product_mismatch"

    other_price = _paid(price="price_other")
    assert fulfillment_decision(other_price, "user-1", "a@example.com", None, NOW, "price_who")["reason"] == "price_mismatch"
    unpaid = dict(_paid(), payment_status="unpaid")
    assert fulfillment_decision(unpaid, "user-1", "a@example.com", None, NOW, "price_who")["reason"] == "unpaid"
    assert fulfillment_decision(_paid(user_id="other"), "user-1", "a@example.com", None, NOW, "price_who")["reason"] == "user_mismatch"


def test_price_matches_the_migration():
    import checkout

    sql = (Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "20261201_whodunit_night.sql").read_text()
    assert f"now(), now(), {checkout.PRICE_CENTS}" in sql
    assert "whodunit_night" in sql
    assert "enable row level security" in sql
    assert "delete_expired_whodunit_kits" in sql
    webhook = (
        Path(__file__).resolve().parents[3] / "supabase" / "functions" / "stripe-checkout-webhook" / "index.ts"
    ).read_text()
    assert 'product === "whodunit_night"' in webhook
    assert webhook.index('product === "whodunit_night"') < webhook.index("is_paid_user: true")
