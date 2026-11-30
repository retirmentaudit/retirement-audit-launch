"""Refinance arithmetic. No network."""

from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP

from engine import (
    analyze,
    build,
    duration_label,
    make_sample,
    plan_from_dict,
    plan_to_dict,
    rate_what_ifs,
    scheduled_payment,
    simple_break_even_text,
    term_what_ifs,
)


def test_classic_30_year_payment_and_first_two_months():
    payment = scheduled_payment(Decimal("200000"), Decimal("6"), 360)
    assert payment == Decimal("1199.10")
    result = analyze(
        replace(
            make_sample(),
            balance=Decimal("200000.00"),
            current_apr=Decimal("6"),
            remaining_months=360,
            new_apr=Decimal("6"),
            new_months=360,
            closing_costs=Decimal("0"),
            cash_at_closing=Decimal("0"),
        )
    )
    assert result.ok
    first = result.keep.rows[0]
    second = result.keep.rows[1]
    assert first.payment == Decimal("1199.10")
    assert first.interest == Decimal("1000.00")
    assert first.principal == Decimal("199.10")
    assert first.balance == Decimal("199800.90")
    assert second.interest == Decimal("999.00")
    assert result.keep.months == 360
    assert result.keep.rows[-1].balance == Decimal("0.00")
    assert result.keep.rows[-1].payment == Decimal("1200.14")
    assert result.keep.total_interest == Decimal("231677.04")


def test_zero_percent_loan_is_even_principal():
    payment = scheduled_payment(Decimal("1200"), Decimal("0"), 12)
    assert payment == Decimal("100.00")
    result = analyze(
        replace(
            make_sample(),
            balance=Decimal("1200.00"),
            current_apr=Decimal("0"),
            remaining_months=12,
            new_apr=Decimal("0"),
            new_months=12,
            closing_costs=Decimal("0"),
            cash_at_closing=Decimal("0"),
            horizon_months=12,
        )
    )
    assert result.keep.total_interest == Decimal("0.00")
    assert result.keep.months == 12
    assert result.keep.rows[-1].balance == Decimal("0.00")


def test_sample_break_even_and_interest_identity():
    result = analyze(make_sample("Texas"))
    assert result.ok
    assert result.plan.state == "TX"
    assert result.keep.scheduled_payment == Decimal("2281.74")
    assert result.refi.scheduled_payment == Decimal("1944.35")
    assert result.payment_savings == Decimal("337.39")
    assert result.simple_reason == "cash"
    assert result.simple_breakeven_months == 18
    assert result.true_breakeven_month == 20
    assert result.horizon.month == 84
    assert result.horizon.ahead == Decimal("17079.36")
    assert result.horizon.ahead == (
        result.horizon.keep_interest - result.horizon.refi_interest - result.plan.closing_costs
    )
    assert result.at_payoff.ahead == (
        result.keep.total_interest - result.refi.total_interest - result.plan.closing_costs
    )
    assert result.at_payoff.ahead == Decimal("6131.04")
    assert result.keep.rows[0].interest == Decimal("1933.33")
    assert result.refi.rows[0].interest == Decimal("1633.33")
    assert result.refi.rows[0].principal == Decimal("311.02")
    assert "1 year 6 months" in simple_break_even_text(result)
    assert duration_label(20) == "1 year 8 months"
    # Hand check: 320,000 * 7.25% / 12 = 1,933.333... → 1,933.33
    hand = (Decimal("320000") * Decimal("7.25") / Decimal(100) / Decimal(12)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    assert hand == Decimal("1933.33")


def test_rolled_costs_raise_the_new_balance_and_skip_the_cash_count():
    rolled = analyze(replace(make_sample(), cash_at_closing=Decimal("0.00")))
    assert rolled.plan.new_principal == Decimal("325800.00")
    assert rolled.simple_reason == "rolled_only"
    assert rolled.simple_breakeven_months is None
    assert rolled.true_breakeven_month == 22
    assert rolled.refi.scheduled_payment == Decimal("1979.60")


def test_a_shorter_term_can_raise_the_payment_and_still_pull_ahead():
    rows = {row.label: row for row in term_what_ifs(make_sample())}
    fifteen = rows["15-year new loan"]
    assert fifteen.payment == Decimal("2722.00")
    assert fifteen.payment > analyze(make_sample()).keep.scheduled_payment
    assert fifteen.true_breakeven_month == 18
    assert fifteen.horizon_ahead == Decimal("33063.61")


def test_rate_what_ifs_move_the_horizon_in_order():
    rows = rate_what_ifs(make_sample())
    ahead = [row.horizon_ahead for row in rows]
    assert ahead == sorted(ahead, reverse=True)
    assert rows[2].label == "Rate you typed"
    assert rows[2].horizon_ahead == Decimal("17079.36")


def test_validation_and_round_trip():
    sample = make_sample()
    assert plan_from_dict(plan_to_dict(sample)) == sample
    missing = build({"balance": 0, "state": "TX", "current_apr": 7, "new_apr": 6, "remaining_months": 360,
                      "new_months": 360, "horizon_months": 84, "start_year": 2027, "start_month": 1})
    assert missing.ok is False
    assert any("payoff balance" in error.lower() for error in missing.errors)
    too_much_cash = build({
        "balance": "100000", "state": "CA", "current_apr": 7, "new_apr": 6,
        "remaining_months": 360, "new_months": 360, "horizon_months": 84,
        "current_extra": 0, "new_extra": 0, "closing_costs": "1000", "cash_at_closing": "1500",
        "start_year": 2027, "start_month": 1,
    })
    assert any("cash at closing" in error.lower() for error in too_much_cash.errors)
    no_state = build({
        "balance": "100000", "state": "", "current_apr": 7, "new_apr": 6,
        "remaining_months": 12, "new_months": 12, "horizon_months": 12,
        "start_year": 2027, "start_month": 1,
    })
    assert any("state" in error.lower() for error in no_state.errors)
