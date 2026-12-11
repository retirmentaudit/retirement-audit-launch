"""Guest checkout. These tests do not call Stripe or Supabase."""

from pathlib import Path

from checkout import (
    CHECKOUT_DISPLAY_NAME,
    CHECKOUT_SUBMIT_MESSAGE,
    PRODUCT,
    PUBLIC_APP_URL,
    GuestLedger,
    cached_checkout_url,
    guest_checkout_block_reason,
    guest_checkout_params,
    guest_payment_decision,
    stripe_pay_link,
)
from engine import make_scenario, scenario_to_dict
from store import plans_csv, scenario_fingerprint
from engine import build_audit

TOKEN = "local-demo-unlock-token"
PRICE = "price_loan"
ROOT = Path(__file__).resolve().parents[3]
MIGRATION = ROOT / "supabase" / "migrations" / "20261201_loan_guest_checkout.sql"


def _session(purchase_id, sha, email="buyer@example.com", session_id="cs_guest_paid", price=PRICE, status="paid"):
    return {
        "id": session_id,
        "payment_status": status,
        "mode": "payment",
        "client_reference_id": purchase_id,
        "customer_email": email,
        "metadata": {
            "product": PRODUCT,
            "price_id": price,
            "purchase": "one_time",
            "guest": "1",
            "purchase_id": purchase_id,
            "scenario_sha256": sha,
        },
        "line_items": {"data": [{"price": {"id": price}}]},
    }


def test_short_form_scenario_is_what_checkout_signs():
    from engine import LoanInput

    scenario = make_scenario(
        loans=(LoanInput(20_000, 6.5, "Direct Unsubsidized", "no"),),
        agi=40_000,
        family_size=1,
        state="TX",
    )
    digest = scenario_fingerprint(scenario)
    params = guest_checkout_params(
        price_id=PRICE,
        app_url=PUBLIC_APP_URL,
        state="TX",
        purchase_id="purchase-short",
        scenario_sha256=digest,
    )
    assert params["metadata"]["scenario_sha256"] == digest
    assert len(params["metadata"]["scenario_sha256"]) == 64
    interface = (ROOT / "apps" / "loan-plan-audit" / "interface.py").read_text(encoding="utf-8")
    form = interface[interface.index("def _short_form"):interface.index("def _show_teaser")]
    assert "Total federal loan balance" in form
    assert "Average interest rate (%)" in form
    assert "Annual income" in form
    assert "State of residence" in form
    assert "_checkout_panel" in form
    panel = interface[interface.index("def _checkout_panel"):interface.index("def _save_panel")]
    assert "stripe_pay_link" in panel
    assert 'target="_top"' not in form or "stripe_pay_link" in panel


def test_guest_checkout_does_not_require_an_account_and_uses_the_real_return_url():
    assert guest_checkout_block_reason(state="TX", agreed_to_terms=True, price_id=PRICE) is None
    assert guest_checkout_block_reason(state="CA", agreed_to_terms=True, price_id=PRICE) == "state_unavailable"
    params = guest_checkout_params(
        price_id=PRICE,
        app_url="https://your-streamlit-app-url.streamlit.app",
        state="TX",
        purchase_id="purchase-1",
        scenario_sha256="a" * 64,
    )
    assert "customer_email" not in params
    assert params["client_reference_id"] == "purchase-1"
    assert params["metadata"]["guest"] == "1"
    assert params["success_url"].startswith(PUBLIC_APP_URL + "?checkout=success&session_id=")
    assert params["cancel_url"] == PUBLIC_APP_URL + "?checkout=cancel"
    assert "your-streamlit-app-url" not in params["success_url"]
    assert params["line_items"] == [{"price": PRICE, "quantity": 1}]
    assert "price_data" not in params["line_items"][0]
    assert params["branding_settings"]["display_name"] == CHECKOUT_DISPLAY_NAME
    assert "Student Loan Plan Picker full report" in CHECKOUT_SUBMIT_MESSAGE
    assert params["custom_text"]["submit"]["message"] == CHECKOUT_SUBMIT_MESSAGE
    assert "payment_method_types" not in params


def test_unpaid_or_query_string_alone_does_not_unlock():
    scenario = make_scenario()
    sha = scenario_fingerprint(scenario)
    ledger = GuestLedger()
    prepared = ledger.prepare(scenario_to_dict(scenario), sha, TOKEN, TOKEN)
    unpaid = _session(prepared["id"], sha, status="unpaid")
    assert guest_payment_decision(unpaid, PRICE)["reason"] == "unpaid"
    assert guest_payment_decision({"id": "cs_guest_paid"}, PRICE)["reason"] == "unpaid"
    claimed = ledger.claim(prepared["id"], "cs_guest_paid", "buyer@example.com", sha, TOKEN, "not-the-token")
    assert claimed["reason"] == "forged"
    assert ledger.rows[prepared["id"]]["status"] == "pending"


def test_paid_session_unlocks_only_its_own_scenario():
    scenario = make_scenario()
    other = make_scenario(agi=90_000)
    sha = scenario_fingerprint(scenario)
    ledger = GuestLedger()
    prepared = ledger.prepare(scenario_to_dict(scenario), sha, TOKEN, TOKEN)
    session = _session(prepared["id"], sha)
    decision = guest_payment_decision(session, PRICE)
    assert decision["ok"] is True
    wrong = ledger.claim(prepared["id"], decision["session_id"], decision["email"], "b" * 64, TOKEN, TOKEN)
    assert wrong["reason"] == "scenario_mismatch"
    assert ledger.rows[prepared["id"]]["status"] == "pending"
    opened = ledger.claim(
        decision["purchase_id"],
        decision["session_id"],
        decision["email"],
        decision["scenario_sha256"],
        TOKEN,
        TOKEN,
    )
    assert opened["ok"] is True
    assert opened["scenario"]["agi"] == scenario_to_dict(scenario)["agi"]
    again = ledger.claim(prepared["id"], decision["session_id"], decision["email"], sha, TOKEN, TOKEN)
    assert again["reason"] == "already_unlocked"
    second = ledger.prepare(scenario_to_dict(other), scenario_fingerprint(other), TOKEN, TOKEN)
    reused = ledger.claim(second["id"], decision["session_id"], decision["email"], scenario_fingerprint(other), TOKEN, TOKEN)
    assert reused["reason"] == "session_reused"
    assert ledger.rows[second["id"]]["status"] == "pending"


def test_email_recovery_returns_only_that_buyers_paid_report():
    scenario = make_scenario()
    sha = scenario_fingerprint(scenario)
    ledger = GuestLedger()
    prepared = ledger.prepare(scenario_to_dict(scenario), sha, TOKEN, TOKEN)
    ledger.claim(prepared["id"], "cs_guest_paid", "Buyer@Example.com", sha, TOKEN, TOKEN)
    own = ledger.by_email("buyer@example.com", TOKEN, TOKEN)
    assert own["ok"] is True
    assert own["purchases"][0]["scenario"]["agi"] == 53000
    other = ledger.by_email("someoneelse@example.com", TOKEN, TOKEN)
    assert other["reason"] == "not_found"
    forged = ledger.by_email("buyer@example.com", "nope-not-the-token", TOKEN)
    assert forged["reason"] == "forged"


def test_terms_check_turns_the_pay_control_into_one_stripe_link():
    digest = "a" * 64
    assert cached_checkout_url(None, digest) is None
    assert cached_checkout_url({"sha": digest, "url": "https://checkout.stripe.com/c/pay/cs_test"}, digest) == (
        "https://checkout.stripe.com/c/pay/cs_test"
    )
    assert cached_checkout_url({"sha": "b" * 64, "url": "https://checkout.stripe.com/c/pay/cs_test"}, digest) is None
    link = stripe_pay_link("Get the full report for $1.99", "https://checkout.stripe.com/c/pay/cs_test")
    assert 'target="_blank"' in link
    assert 'target="_top"' not in link
    assert 'href="https://checkout.stripe.com/c/pay/cs_test"' in link
    assert "window.open" not in link
    interface = (ROOT / "apps" / "loan-plan-audit" / "interface.py").read_text(encoding="utf-8")
    panel = interface[interface.index("def _checkout_panel"):interface.index("def _save_panel")]
    assert "window.parent.location" not in panel
    assert "window.top.location" not in panel
    assert "st.link_button" not in panel
    assert "stripe_pay_link" in panel
    assert "agreed_terms" in panel


def test_guest_migration_rejects_client_writes_and_reused_sessions():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "enable row level security" in sql
    assert "revoke all on table public.loan_guest_purchases" in sql
    assert "scenario mismatch" in sql
    assert "session already used" in sql
    assert "not allowed" in sql
    assert "payment_status" not in sql
    assert "prepare_loan_guest_purchase" in sql
    assert "claim_loan_guest_purchase" in sql


def test_paid_report_csv_includes_plan_names():
    plans = build_audit(make_scenario()).worlds["primary"]
    text = plans_csv(plans)
    assert text.splitlines()[0].startswith("plan,eligible,first_year_monthly")
    assert "RAP" in text
    assert "221" in text
