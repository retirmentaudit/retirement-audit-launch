"""Rate arithmetic. No network."""

from dataclasses import replace
from decimal import Decimal

from engine import (
    FIGURES_YEAR,
    MEDICARE_EMPLOYEE,
    SS_EMPLOYEE,
    SS_SELF,
    WAGE_BASE_2026,
    analyze,
    freelance_from_rate,
    make_sample,
    plan_from_dict,
    plan_to_dict,
    wage_side,
)


def test_2026_wage_base_employee_shares():
    assert FIGURES_YEAR == 2026
    assert WAGE_BASE_2026 == Decimal("184500")
    side = wage_side(WAGE_BASE_2026, Decimal("0"), Decimal("0"), Decimal("0"), WAGE_BASE_2026)
    assert side.social_security == Decimal("11439.00")
    assert side.medicare == money_check(WAGE_BASE_2026 * MEDICARE_EMPLOYEE)
    assert side.medicare == Decimal("2675.25")
    assert WAGE_BASE_2026 * SS_SELF == Decimal("22878.00")
    assert SS_EMPLOYEE == Decimal("0.062")


def money_check(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def test_sample_salary_leftover_and_rate():
    result = analyze(make_sample("Texas"))
    assert result.ok
    assert result.plan.state == "TX"
    wage = result.wage
    assert wage.social_security == Decimal("5580.00")
    assert wage.medicare == Decimal("1305.00")
    assert wage.income_set_aside == Decimal("19800.00")
    assert wage.spendable == Decimal("59115.00")
    assert wage.salary - wage.social_security - wage.medicare - wage.income_set_aside - wage.health - wage.job_costs == wage.spendable
    solved = result.solved
    assert solved.rate == Decimal("103.88")
    assert solved.hours == 968
    assert solved.billings == Decimal("100555.84")
    assert solved.profit == solved.billings - solved.expenses - solved.health
    assert solved.se_tax == solved.social_security + solved.medicare
    assert solved.spendable == solved.profit - solved.se_tax - solved.income_set_aside
    assert solved.spendable >= wage.spendable
    below = freelance_from_rate(
        solved.rate - Decimal("0.01"), solved.hours, result.plan.expenses,
        result.plan.freelance_health, result.plan.tax_percent, result.plan.wage_base,
    )
    assert below.spendable < wage.spendable
    assert result.current.rate == Decimal("75.00")
    assert result.current.spendable == Decimal("40825.01")
    assert result.monthly_set_aside == Decimal("2603.40")
    assert result.quarterly_set_aside == Decimal("7810.20")
    assert solved.social_security < Decimal("22878.00")


def test_fewer_hours_raise_the_rate_and_a_lower_percent_can_too():
    result = analyze(make_sample())
    fewer = next(row for row in result.cases if row.label == "4 fewer billable hours a week")
    assert fewer.hours_per_week == 18
    assert fewer.rate == Decimal("126.97")
    assert fewer.rate > result.solved.rate
    lower_percent = next(row for row in result.cases if row.label == "Set-aside percent at 12%")
    assert lower_percent.rate == Decimal("104.72")
    assert lower_percent.rate > result.solved.rate
    assert not any("wage-base cap" in row.label for row in result.cases)


def test_social_security_stops_at_the_wage_base():
    plan = replace(
        make_sample(),
        salary=Decimal("250000.00"),
        job_health=Decimal("0"),
        job_costs=Decimal("0"),
        expenses=Decimal("0"),
        freelance_health=Decimal("0"),
        current_rate=Decimal("0"),
    )
    result = analyze(plan)
    assert result.wage.social_security == Decimal("11439.00")
    assert result.wage.medicare == Decimal("3625.00")
    assert result.solved.social_security == Decimal("22878.00")
    assert any(row.label == "Social Security tax with no wage-base cap" for row in result.cases)
    capped = result.solved.rate
    open_cap = next(row for row in result.cases if "no wage-base cap" in row.label)
    assert open_cap.rate != capped


def test_round_trip_and_rejected_inputs():
    plan = make_sample()
    assert plan_from_dict(plan_to_dict(plan)) == plan
    missing = analyze(replace(plan, state=""))
    assert missing.ok is False
    assert any("state" in error.lower() for error in missing.errors)
    assert analyze(replace(plan, salary=Decimal("0"))).ok is False
    assert analyze(replace(plan, tax_percent=Decimal("61"))).ok is False
