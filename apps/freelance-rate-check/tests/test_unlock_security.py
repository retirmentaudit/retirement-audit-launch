"""Unlock writes. These tests do not call Stripe or Supabase."""

import re
from pathlib import Path

from checkout import PRODUCT, commit_unlock, unlock_record_decision

NOW = "2026-11-30T00:00:00+00:00"
TOKEN = "local-demo-unlock-token"
PRICE = "price_rate"
ROOT = Path(__file__).resolve().parents[3]
MIGRATION = ROOT / "supabase" / "migrations" / "20261202_freelance_rate_check.sql"
APP = ROOT / "apps" / "freelance-rate-check"


def _paid(user_id="user-1", session_id="cs_test_paid", price=PRICE):
    return {
        "id": session_id,
        "payment_status": "paid",
        "mode": "payment",
        "client_reference_id": user_id,
        "customer_email": "a@example.com",
        "customer": "cus_123",
        "metadata": {"user_id": user_id, "product": PRODUCT, "price_id": price, "purchase": "one_time"},
        "line_items": {"data": [{"price": {"id": price}}]},
    }


def test_forged_and_unpaid_sessions_do_not_unlock():
    forged = commit_unlock(
        session=_paid(),
        user_id="user-1",
        email="a@example.com",
        existing_rows=[],
        now_iso=NOW,
        expected_price_id=PRICE,
        token="not-the-recording-token",
        configured_token=TOKEN,
    )
    assert forged["recorded"] is False
    assert forged["reason"] == "forged"
    unpaid = _paid()
    unpaid["payment_status"] = "unpaid"
    assert commit_unlock(
        session=unpaid, user_id="user-1", email="a@example.com", existing_rows=[], now_iso=NOW,
        expected_price_id=PRICE, token=TOKEN, configured_token=TOKEN,
    )["reason"] == "unpaid"
    wrong = _paid(price="price_other")
    assert commit_unlock(
        session=wrong, user_id="user-1", email="a@example.com", existing_rows=[], now_iso=NOW,
        expected_price_id=PRICE, token=TOKEN, configured_token=TOKEN,
    )["reason"] == "price_mismatch"
    short = unlock_record_decision(
        caller_id="user-1", session_id="cs_test_paid", token="short-token",
        configured_token="short-token", existing_rows=[],
    )
    assert short["reason"] == "forged"


def test_a_session_cannot_be_reused_and_a_paid_match_records_once():
    paid = _paid(session_id="cs_test_once")
    stolen = commit_unlock(
        session=paid, user_id="user-2", email="b@example.com", existing_rows=[], now_iso=NOW,
        expected_price_id=PRICE, token=TOKEN, configured_token=TOKEN,
    )
    assert stolen["reason"] == "user_mismatch"
    already = [{"user_id": "user-1", "product": PRODUCT, "stripe_checkout_session_id": "cs_test_once"}]
    reused = unlock_record_decision(
        caller_id="user-2", session_id="cs_test_once", token=TOKEN, configured_token=TOKEN, existing_rows=already,
    )
    assert reused["reason"] == "session_reused"
    recorded = commit_unlock(
        session=_paid(), user_id="user-1", email="a@example.com", existing_rows=[], now_iso=NOW,
        expected_price_id=PRICE, token=TOKEN, configured_token=TOKEN,
    )
    assert recorded["recorded"] is True
    assert recorded["update"]["amount_cents"] == 1500
    assert "is_paid_user" not in recorded["update"]


def test_migration_is_self_contained_and_leaves_other_apps_alone():
    sql = MIGRATION.read_text(encoding="utf-8")
    lowered = sql.lower()
    assert "not applied" in lowered
    assert "create table if not exists public.freelance_rate_scenarios" in lowered
    assert "enable row level security" in lowered and "force row level security" in lowered
    assert "private.freelance_rate_unlock_gate" in lowered
    assert "security definer" in lowered
    assert "set search_path = ''" in lowered
    assert "(select auth.uid())" in lowered
    assert "session already used" in lowered
    assert "'freelance_rate_check'" in lowered
    assert "1500" in lowered
    assert "grant execute on function public.record_freelance_rate_unlock(text, text) to authenticated" in lowered
    assert "revoke all on function public.record_freelance_rate_unlock(text, text) from public, anon" in lowered
    assert "PASTE_FREELANCE_UNLOCK_RECORD_TOKEN" in sql
    assert "on public.unlocks for insert" not in lowered
    assert "grant insert" not in lowered
    body = lowered
    for line in (
        "does not change user_profiles, scenarios, loan_scenarios, dealer_fee_quotes,",
        "payoff_plans, housing_comparisons, refinance_scenarios, lease_comparisons,",
        "record_loan_unlock, record_dealer_fee_unlock, record_debt_payoff_unlock,",
        "record_rent_or_buy_unlock, record_refinance_unlock, record_lease_or_buy_unlock,",
        "private.loan_unlock_gate, private.dealer_fee_unlock_gate,",
        "private.debt_payoff_unlock_gate, private.rent_or_buy_unlock_gate,",
        "private.refinance_unlock_gate, private.lease_or_buy_unlock_gate,",
        "job_offer_comparisons, record_job_offer_unlock, or private.job_offer_unlock_gate.",
    ):
        body = body.replace(line, "")
    for other in (
        "user_profiles", "loan_scenarios", "dealer_fee_quotes", "payoff_plans",
        "housing_comparisons", "refinance_scenarios", "lease_comparisons",
        "record_loan_unlock", "dealer_fee_unlock_gate", "job_offer_comparisons",
    ):
        assert other not in body, other


def test_no_secret_values_in_the_app_folder():
    for path in APP.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".md", ".toml", ".sql", ".txt"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert not re.search(r"sk_live_[A-Za-z0-9]{8,}", text), path
            assert not re.search(r"sk_test_[A-Za-z0-9]{20,}", text), path
            assert not re.search(r"eyJ[A-Za-z0-9_-]{30,}\.", text), path
