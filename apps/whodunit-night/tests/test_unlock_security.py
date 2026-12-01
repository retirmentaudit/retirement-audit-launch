"""Unlock writes. These tests do not call Stripe or Supabase."""

from checkout import PRODUCT, commit_unlock, unlock_record_decision

NOW = "2026-12-01T00:00:00+00:00"
TOKEN = "local-demo-unlock-token"
PRICE = "price_who"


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


def test_forged_unlock_attempt_is_rejected():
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
    short = unlock_record_decision(
        caller_id="user-1",
        session_id="cs_test_paid",
        token="short-token",
        configured_token="short-token",
        existing_rows=[],
    )
    assert short["reason"] == "forged"


def test_unpaid_session_does_not_unlock_even_with_the_token():
    unpaid = _paid()
    unpaid["payment_status"] = "unpaid"
    result = commit_unlock(
        session=unpaid,
        user_id="user-1",
        email="a@example.com",
        existing_rows=[],
        now_iso=NOW,
        expected_price_id=PRICE,
        token=TOKEN,
        configured_token=TOKEN,
    )
    assert result["recorded"] is False
    assert result["reason"] == "unpaid"


def test_a_session_cannot_unlock_a_second_account():
    reused = unlock_record_decision(
        caller_id="user-2",
        session_id="cs_test_paid",
        token=TOKEN,
        configured_token=TOKEN,
        existing_rows=[{"user_id": "user-1", "product": PRODUCT, "stripe_checkout_session_id": "cs_test_paid"}],
    )
    assert reused["reason"] == "session_reused"
    assert reused["write"] is False


def test_a_paid_matching_session_records_once():
    recorded = commit_unlock(
        session=_paid(),
        user_id="user-1",
        email="a@example.com",
        existing_rows=[],
        now_iso=NOW,
        expected_price_id=PRICE,
        token=TOKEN,
        configured_token=TOKEN,
    )
    assert recorded["recorded"] is True
    assert recorded["update"]["amount_cents"] == 1900
    again = commit_unlock(
        session=_paid(),
        user_id="user-1",
        email="a@example.com",
        existing_rows=[recorded["update"]],
        now_iso=NOW,
        expected_price_id=PRICE,
        token=TOKEN,
        configured_token=TOKEN,
    )
    assert again["reason"] == "already_unlocked"
    assert again["recorded"] is False
