"""Checkout rules. These tests do not call Stripe."""

import pytest

from checkout import (
    CHECKOUT_DISPLAY_NAME,
    CHECKOUT_INTEGRATION_ID,
    CHECKOUT_SUBMIT_MESSAGE,
    PRICE_SETUP_ERROR,
    PRODUCT,
    PUBLIC_APP_URL,
    PriceNotConfigured,
    checkout_block_reason,
    fulfillment_decision,
    onetime_checkout_params,
    resolve_checkout_base,
    session_display_params,
    PRICE_CENTS,
)

NOW = "2026-11-27T00:00:00+00:00"


def _paid(user_id="user-1", email="a@example.com", session_id="cs_123", price="price_loan"):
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


def test_blocked_states_never_reach_checkout():
    for state in ("CA", "California", "ca", "IL", "Illinois"):
        assert checkout_block_reason(state=state, agreed_to_terms=True, price_id="price_loan", logged_in=True) == "state_unavailable"
        with pytest.raises(ValueError, match="not available"):
            onetime_checkout_params("user-1", "a@example.com", "price_loan", "https://loan.example", state=state)
    assert checkout_block_reason(state="TX", agreed_to_terms=True, price_id="price_loan", logged_in=True) is None
    assert checkout_block_reason(state="", agreed_to_terms=True, price_id="price_loan", logged_in=True) == "state_required"
    assert checkout_block_reason(state="TX", agreed_to_terms=False, price_id="price_loan", logged_in=True) == "terms_required"
    assert checkout_block_reason(state="TX", agreed_to_terms=True, price_id="", logged_in=True) == "price_missing"
    assert checkout_block_reason(state="TX", agreed_to_terms=True, price_id="price_loan", logged_in=False) == "login_required"


def test_checkout_is_one_time_and_names_the_secret_when_missing():
    params = onetime_checkout_params("user-1", "a@example.com", "price_loan", "https://loan.example/", state="TX")
    assert params["mode"] == "payment"
    assert params["line_items"] == [{"price": "price_loan", "quantity": 1}]
    assert params["success_url"] == "https://loan.example?checkout=success&session_id={CHECKOUT_SESSION_ID}"
    assert "{CHECKOUT_SESSION_ID}" in params["success_url"]
    assert params["metadata"]["product"] == PRODUCT
    assert params["metadata"]["price_id"] == "price_loan"
    assert "customer_email" in params
    assert params["line_items"][0].get("price_data") is None
    _assert_checkout_names_the_loan_report(params)
    with pytest.raises(PriceNotConfigured, match="STRIPE_PRICE_ID_LOANAUDIT"):
        onetime_checkout_params("user-1", "a@example.com", "", "https://loan.example", state="TX")
    assert "does not create Stripe products or prices" in PRICE_SETUP_ERROR


def _assert_checkout_names_the_loan_report(params):
    """The existing Price id stays. The session names this app on the Checkout page."""
    assert params["line_items"] == [{"price": params["line_items"][0]["price"], "quantity": 1}]
    assert params["branding_settings"]["display_name"] == CHECKOUT_DISPLAY_NAME == "Student Loan Plan Picker"
    assert "Student Loan Plan Picker full report" in params["custom_text"]["submit"]["message"]
    assert params["custom_text"]["submit"]["message"] == CHECKOUT_SUBMIT_MESSAGE
    assert params["integration_identifier"] == CHECKOUT_INTEGRATION_ID
    assert CHECKOUT_INTEGRATION_ID.endswith("kwmxqprt")
    assert "payment_method_types" not in params
    assert session_display_params()["branding_settings"]["display_name"] == "Student Loan Plan Picker"


def test_checkout_return_urls_reject_the_placeholder_host():
    placeholder = "https://your-streamlit-app-url.streamlit.app/"
    assert resolve_checkout_base(placeholder) == PUBLIC_APP_URL
    assert resolve_checkout_base("") == PUBLIC_APP_URL
    assert resolve_checkout_base("http://loanplanaudit.streamlit.app") == PUBLIC_APP_URL
    params = onetime_checkout_params("user-1", "a@example.com", "price_loan", placeholder, state="TX")
    assert params["success_url"].startswith(PUBLIC_APP_URL + "?checkout=success")
    assert params["cancel_url"] == PUBLIC_APP_URL + "?checkout=cancel"
    assert "your-streamlit-app-url" not in params["success_url"]
    assert "your-streamlit-app-url" not in params["cancel_url"]


def test_fulfillment_writes_an_unlock_row_for_this_product_only():
    unlocked = fulfillment_decision(_paid(), "user-1", "a@example.com", None, NOW, "price_loan")
    assert unlocked["ok"] is True
    assert unlocked["reason"] == "unlocked"
    assert unlocked["update"]["product"] == PRODUCT
    assert unlocked["update"]["user_id"] == "user-1"
    assert unlocked["update"]["stripe_checkout_session_id"] == "cs_123"
    assert unlocked["update"]["terms_accepted_at"] == NOW
    assert unlocked["update"]["amount_cents"] == PRICE_CENTS == 199
    assert "is_paid_user" not in unlocked["update"]

    again = fulfillment_decision(_paid(), "user-1", "a@example.com", unlocked["update"], NOW, "price_loan")
    assert again["reason"] == "already_unlocked"
    assert again["update"] is None

    retirement = _paid()
    retirement["metadata"] = {"user_id": "user-1", "product": "retirement_audit"}
    assert fulfillment_decision(retirement, "user-1", "a@example.com", None, NOW, "price_loan")["reason"] == "product_mismatch"

    other_price = _paid(price="price_other")
    assert fulfillment_decision(other_price, "user-1", "a@example.com", None, NOW, "price_loan")["reason"] == "price_mismatch"

    unpaid = dict(_paid(), payment_status="unpaid")
    assert fulfillment_decision(unpaid, "user-1", "a@example.com", None, NOW, "price_loan")["reason"] == "unpaid"
    assert fulfillment_decision(_paid(), None, "a@example.com", None, NOW, "price_loan")["reason"] == "login_required"
    assert fulfillment_decision(_paid(user_id="other"), "user-1", "a@example.com", None, NOW, "price_loan")["reason"] == "user_mismatch"


def test_reprice_migration_records_199_cents_for_loan():
    from pathlib import Path

    sql = (Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "20261204_reprice_unlock_amounts.sql").read_text()
    assert "loan_plan_audit" in sql
    assert f"\n    {PRICE_CENTS}\n" in sql
    assert "security definer" in sql.lower()
    assert "set search_path = ''" in sql.lower()
