"""Counted-pay arithmetic. No network."""

from dataclasses import replace
from decimal import Decimal

from engine import analyze, build, make_sample, money, plan_from_dict, plan_to_dict, project_role


def test_sample_year_one_matches_the_hand_check():
    result = analyze(make_sample("Texas"))
    assert result.ok
    assert result.plan.state == "TX"
    current = result.role_a.year_one
    new = result.role_b.year_one
    assert current.salary == Decimal("92000.00")
    assert current.bonus == Decimal("4600.00")
    assert current.match == Decimal("3680.00")
    assert current.health == Decimal("2520.00")
    assert current.commute == Decimal("4320.00")
    assert current.paycheck == Decimal("89760.00")
    assert current.counted == Decimal("93440.00")
    assert new.salary == Decimal("105000.00")
    assert new.bonus == Decimal("10500.00")
    assert new.match == Decimal("3150.00")
    assert new.other_cash == Decimal("1200.00")
    assert new.signing == Decimal("8000.00")
    assert new.health == Decimal("1080.00")
    assert new.commute == Decimal("3168.00")
    assert new.paycheck == Decimal("119252.00")
    assert new.counted == Decimal("123602.00")
    assert result.gap_year_one == Decimal("30162.00")
    assert result.role_a.hourly == Decimal("47.92")
    assert result.role_b.hourly == Decimal("53.47")
    assert result.role_a.total == Decimal("289435.45")
    assert result.role_b.total == Decimal("365591.29")
    assert result.gap_total == Decimal("76155.84")
    assert result.role_b.signing_kept is True
    assert result.role_a.signing_kept is False


def test_raise_compounds_from_the_original_salary():
    result = analyze(make_sample())
    third = result.role_a.years[2]
    assert third.salary == Decimal("97602.80")
    assert third.bonus == Decimal("4880.14")
    assert third.match == Decimal("3904.11")
    assert third.health == Decimal("2520.00")
    assert third.commute == Decimal("4320.00")
    assert third.counted == third.salary + third.bonus + third.match + third.other_cash + third.signing - third.health - third.commute


def test_signing_bonus_is_left_out_when_the_stay_misses_the_cliff():
    plan = make_sample()
    missed = replace(plan, role_b=replace(plan.role_b, signing_keep_months=48))
    result = analyze(missed)
    assert result.role_b.signing_kept is False
    assert result.role_b.year_one.signing == Decimal("0.00")
    assert result.role_b.year_one.counted == Decimal("115602.00")
    assert result.gap_total == Decimal("68155.84")


def test_what_ifs_change_one_assumption():
    result = analyze(make_sample())
    labels = [row.label for row in result.what_ifs]
    assert "Bonus set to 0% on both" in labels
    assert "If the stay is 1 year" in labels
    assert "If the stay is 5 years" in labels
    assert "Signing bonuses left out" in labels
    signing = next(row for row in result.what_ifs if row.label == "Signing bonuses left out")
    assert signing.gap == Decimal("68155.84")
    one_year = next(row for row in result.what_ifs if row.years == 1)
    assert one_year.gap == Decimal("30162.00")


def test_match_is_not_in_the_hourly_figure():
    role = project_role(make_sample().role_a, 1)
    hours = Decimal(42 * 48)
    assert role.hourly == money((Decimal("92000.00") + Decimal("4600.00")) / hours)
    assert role.hourly == Decimal("47.92")


def test_round_trip_and_rejected_inputs():
    plan = make_sample()
    assert plan_from_dict(plan_to_dict(plan)) == plan
    missing = build({"state": "", "years": 3, "role_a": {"salary": 1}, "role_b": {"salary": 1}})
    assert missing.ok is False
    assert any("state" in error.lower() for error in missing.errors)
    empty = build({"state": "TX", "years": 3, "role_a": {"salary": 0}, "role_b": {"salary": 0}})
    assert any("salary" in error.lower() for error in empty.errors)
    secret = build({
        "state": "TX",
        "years": 1,
        "role_a": {"nickname": "123-45-6789", "salary": 10},
        "role_b": {"salary": 10},
    })
    assert secret.ok is False
    assert any("Social Security" in error for error in secret.errors)
