"""Payoff arithmetic. No network."""

from decimal import Decimal

from engine import (
    Debt,
    PlanInput,
    build_plan,
    duration_label,
    extra_scenarios,
    interest_saved,
    make_sample,
    plan_from_dict,
    plan_to_dict,
    simulate,
)


def test_one_balance_matches_hand_amortization():
    plan = PlanInput(
        (Debt("Card", Decimal("1000.00"), Decimal("12.00"), Decimal("100.00")),),
        Decimal("0.00"),
        2026,
        1,
        "TX",
    )
    result = simulate(plan, "avalanche")
    assert result.pays_off is True
    assert result.stalled is False
    assert result.months == 11
    assert result.total_interest == Decimal("58.98")
    assert result.total_paid == Decimal("1058.98")
    assert [row.balance for row in result.schedule[:3]] == [
        Decimal("910.00"),
        Decimal("819.10"),
        Decimal("727.29"),
    ]
    assert result.schedule[0].interest == Decimal("10.00")
    assert result.schedule[-1].balance == Decimal("0.00")
    assert result.schedule[-1].payment == Decimal("58.98")


def test_avalanche_costs_less_interest_than_snowball_and_pays_the_higher_rate_first():
    plan = PlanInput(
        (
            Debt("High", Decimal("5000.00"), Decimal("24.00"), Decimal("100.00")),
            Debt("Low", Decimal("1000.00"), Decimal("6.00"), Decimal("30.00")),
        ),
        Decimal("200.00"),
        2026,
        12,
        "TX",
    )
    avalanche = simulate(plan, "avalanche")
    snowball = simulate(plan, "snowball")
    minimum = simulate(plan, "minimum")
    assert avalanche.payoff_order == ("High", "Low")
    assert snowball.payoff_order == ("Low", "High")
    assert avalanche.total_interest < snowball.total_interest
    assert avalanche.months == 22
    assert avalanche.total_interest == Decimal("1222.70")
    assert snowball.months == 23
    assert snowball.total_interest == Decimal("1470.48")
    assert minimum.pays_off is False


def test_sample_plan_numbers_and_focus():
    sample = make_sample()
    comparison = build_plan(
        [{"name": d.name, "balance": d.balance, "apr": d.apr, "minimum": d.minimum} for d in sample.debts],
        sample.extra_payment,
        sample.start_year,
        sample.start_month,
        "Texas",
    )
    assert comparison.ok
    assert comparison.focus == "avalanche"
    assert comparison.methods["avalanche"].months == 25
    assert comparison.methods["avalanche"].total_interest == Decimal("1420.92")
    assert comparison.methods["snowball"].months == 25
    assert comparison.methods["snowball"].total_interest == Decimal("1537.53")
    assert comparison.methods["minimum"].months == 87
    assert comparison.methods["minimum"].total_interest == Decimal("4883.83")
    assert interest_saved(comparison, "avalanche") == Decimal("3462.91")
    assert comparison.methods["avalanche"].payoff_order[0] == "Store card"
    assert duration_label(25) == "2 years 1 month"
    again = plan_from_dict(plan_to_dict(comparison.plan))
    assert again.debts[0].balance == Decimal("1800.00")
    assert extra_scenarios(comparison.plan, "avalanche")[1]["extra"] == Decimal("200.00")


def test_minimum_below_interest_stops_instead_of_compounding_for_50_years():
    plan = PlanInput(
        (Debt("Big", Decimal("5000.00"), Decimal("24.00"), Decimal("25.00")),),
        Decimal("0.00"),
        2026,
        1,
        "TX",
    )
    result = simulate(plan, "minimum")
    assert result.shortfalls == ("Big",)
    assert result.pays_off is False
    assert result.stalled is True
    assert len(result.schedule) == 36
    assert result.remaining < Decimal("20000")


def test_a_later_rollover_is_not_cut_off_early():
    plan = PlanInput(
        (
            Debt("Slow", Decimal("4000.00"), Decimal("0.00"), Decimal("100.00")),
            Debt("Card", Decimal("5000.00"), Decimal("12.00"), Decimal("20.00")),
        ),
        Decimal("0.00"),
        2026,
        1,
        "TX",
    )
    result = simulate(plan, "avalanche")
    assert result.pays_off is True
    assert result.stalled is False
    assert result.months == 118
    assert result.payoff_order == ("Slow", "Card")


def test_rejects_account_numbers_and_a_missing_state():
    rejected = build_plan(
        [{"name": "4111111111111111", "balance": 500, "apr": 10, "minimum": 25}],
        0,
        2026,
        1,
        "TX",
    )
    assert rejected.ok is False
    assert any("nickname" in error for error in rejected.errors)
    missing = build_plan(
        [{"name": "Card", "balance": 500, "apr": 10, "minimum": 25}],
        0,
        2026,
        1,
        "",
    )
    assert missing.ok is False
    assert any("state" in error.lower() for error in missing.errors)
    empty = build_plan([], 0, 2026, 1, "CA")
    assert empty.ok is False
