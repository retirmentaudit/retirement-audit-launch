"""Hourly rate that leaves the same leftover as a salary, from numbers you type.

No network. Employee FICA uses 6.2% Social Security up to the wage base and
1.45% Medicare on all of the salary. Self-employment tax uses the same rates
on both shares (12.4% and 2.9%) after multiplying profit by 92.35%. Half of
that self-employment tax is subtracted before the income-tax percent you type.
The percent is yours. This is not a bracket, a filing status, or a tax return.

Additional Medicare tax, state tax, the standard deduction, credits, and the
qualified business income deduction are not included. The 2026 Social Security
wage base published by the SSA is the default and can be changed.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP

from states import normalize_state

CENT = Decimal("0.01")
FIGURES_YEAR = 2026
WAGE_BASE_2026 = Decimal("184500")
SE_NET_FACTOR = Decimal("0.9235")
SS_EMPLOYEE = Decimal("0.062")
SS_SELF = Decimal("0.124")
MEDICARE_EMPLOYEE = Decimal("0.0145")
MEDICARE_SELF = Decimal("0.029")
MAX_MONEY = Decimal("5000000")
MAX_TAX = Decimal("60")
_NO_CAP = Decimal("100000000")


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class RateInput:
    state: str
    salary: Decimal
    job_health: Decimal
    job_costs: Decimal
    expenses: Decimal
    freelance_health: Decimal
    hours_per_week: int
    weeks: int
    tax_percent: Decimal
    wage_base: Decimal
    current_rate: Decimal


@dataclass(frozen=True)
class WageSide:
    salary: Decimal
    social_security: Decimal
    medicare: Decimal
    income_set_aside: Decimal
    health: Decimal
    job_costs: Decimal
    spendable: Decimal


@dataclass(frozen=True)
class FreelanceSide:
    rate: Decimal
    hours: int
    billings: Decimal
    expenses: Decimal
    health: Decimal
    profit: Decimal
    social_security: Decimal
    medicare: Decimal
    se_tax: Decimal
    half_se: Decimal
    income_set_aside: Decimal
    spendable: Decimal


@dataclass(frozen=True)
class RateCase:
    label: str
    rate: Decimal
    billings: Decimal
    spendable: Decimal
    gap: Decimal
    hours_per_week: int
    weeks: int


@dataclass(frozen=True)
class RateResult:
    ok: bool
    errors: tuple[str, ...]
    plan: RateInput | None = None
    wage: WageSide | None = None
    solved: FreelanceSide | None = None
    current: FreelanceSide | None = None
    salary_leaves_nothing: bool = False
    monthly_set_aside: Decimal | None = None
    quarterly_set_aside: Decimal | None = None
    cases: tuple[RateCase, ...] = ()


def make_sample(state: str = "TX") -> RateInput:
    """Replace a $90,000 salary at 22% set-aside, 22 billable hours, 44 weeks.

    The employee pays $1,800 a year for health and $2,400 of other job costs.
    Freelance health is $6,600 and other business expenses are $3,600.
    A rate already being charged, $75, is included so the gap is visible.
    The wage base is the 2026 SSA figure, $184,500.
    """
    return RateInput(
        state=normalize_state(state) or "TX",
        salary=money("90000"),
        job_health=money("1800"),
        job_costs=money("2400"),
        expenses=money("3600"),
        freelance_health=money("6600"),
        hours_per_week=22,
        weeks=44,
        tax_percent=Decimal("22"),
        wage_base=WAGE_BASE_2026,
        current_rate=money("75"),
    )


def wage_side(salary: Decimal, health: Decimal, job_costs: Decimal, tax_percent: Decimal, wage_base: Decimal) -> WageSide:
    """Employee leftover. FICA is not subtracted before the set-aside percent."""
    salary = money(salary)
    rate = tax_percent / Decimal(100)
    social_security = money(min(salary, wage_base) * SS_EMPLOYEE)
    medicare = money(salary * MEDICARE_EMPLOYEE)
    income = money(salary * rate)
    health = money(health)
    job_costs = money(job_costs)
    return WageSide(
        salary=salary,
        social_security=social_security,
        medicare=medicare,
        income_set_aside=income,
        health=health,
        job_costs=job_costs,
        spendable=salary - social_security - medicare - income - health - job_costs,
    )


def freelance_from_rate(
    rate: Decimal,
    hours: int,
    expenses: Decimal,
    health: Decimal,
    tax_percent: Decimal,
    wage_base: Decimal,
) -> FreelanceSide:
    """One year at a billable rate. Profit at or below zero has no self-employment tax."""
    rate = money(rate)
    billings = money(rate * Decimal(hours))
    expenses = money(expenses)
    health = money(health)
    profit = billings - expenses - health
    zero = Decimal("0.00")
    if profit <= 0:
        return FreelanceSide(
            rate, hours, billings, expenses, health, profit,
            zero, zero, zero, zero, zero, profit,
        )
    se_base = profit * SE_NET_FACTOR
    social_security = money(min(se_base, wage_base) * SS_SELF)
    medicare = money(se_base * MEDICARE_SELF)
    se_tax = social_security + medicare
    half = money(se_tax / 2)
    income_base = profit - half
    if income_base < 0:
        income_base = zero
    income = money(income_base * (tax_percent / Decimal(100)))
    return FreelanceSide(
        rate=rate,
        hours=hours,
        billings=billings,
        expenses=expenses,
        health=health,
        profit=profit,
        social_security=social_security,
        medicare=medicare,
        se_tax=se_tax,
        half_se=half,
        income_set_aside=income,
        spendable=profit - se_tax - income,
    )


def _profit_unrounded(target: Decimal, tax_percent: Decimal, wage_base: Decimal) -> Decimal:
    """Profit whose unrounded leftover equals target. A starting point for the cent search."""
    t = tax_percent / Decimal(100)
    full = SE_NET_FACTOR * (SS_SELF + MEDICARE_SELF)
    k = (1 - t) - full * (1 - t / 2)
    if k <= 0:
        raise ValueError("set-aside percent is too high to solve")
    under_cap = target / k
    if under_cap * SE_NET_FACTOR <= wage_base:
        return under_cap
    social_security_cap = wage_base * SS_SELF
    medicare_only = SE_NET_FACTOR * MEDICARE_SELF
    k_high = (1 - t) - medicare_only * (1 - t / 2)
    over_cap = (target + social_security_cap * (1 - t / 2)) / k_high
    if over_cap * SE_NET_FACTOR >= wage_base:
        return over_cap
    return wage_base / SE_NET_FACTOR


def solve_rate(
    target: Decimal,
    hours: int,
    expenses: Decimal,
    health: Decimal,
    tax_percent: Decimal,
    wage_base: Decimal,
) -> Decimal:
    """Smallest rate, in cents, whose leftover is at least target.

    A negative target is treated as zero: the rate covers costs and the tax
    on those costs, and the caller says the salary itself left nothing.
    """
    if hours < 1:
        raise ValueError("hours")
    goal = target if target > 0 else Decimal("0.00")
    costs = money(expenses) + money(health)
    guess = money((_profit_unrounded(goal, tax_percent, wage_base) + costs) / Decimal(hours))
    rate = max(Decimal("0.00"), guess - Decimal("1.00"))
    last = rate
    for _ in range(20000):
        side = freelance_from_rate(rate, hours, expenses, health, tax_percent, wage_base)
        if side.spendable >= goal:
            return rate
        last = rate
        rate = money(rate + CENT)
        if rate == last:
            break
    raise ValueError("The rate could not be solved for these numbers.")


def _case(label: str, plan: RateInput) -> RateCase:
    """Solve again. Tax percent and wage base are applied to the salary side too."""
    wage = wage_side(plan.salary, plan.job_health, plan.job_costs, plan.tax_percent, plan.wage_base)
    hours = plan.hours_per_week * plan.weeks
    rate = solve_rate(
        max(wage.spendable, Decimal("0.00")),
        hours,
        plan.expenses,
        plan.freelance_health,
        plan.tax_percent,
        plan.wage_base,
    )
    side = freelance_from_rate(rate, hours, plan.expenses, plan.freelance_health, plan.tax_percent, plan.wage_base)
    return RateCase(
        label=label,
        rate=rate,
        billings=side.billings,
        spendable=side.spendable,
        gap=money(side.spendable - wage.spendable),
        hours_per_week=plan.hours_per_week,
        weeks=plan.weeks,
    )


def rate_cases(plan: RateInput, solved: FreelanceSide) -> tuple[RateCase, ...]:
    rows = []
    if plan.hours_per_week > 4:
        rows.append(_case("4 fewer billable hours a week", replace(plan, hours_per_week=plan.hours_per_week - 4)))
    if plan.weeks > 6:
        rows.append(_case("6 fewer billable weeks", replace(plan, weeks=plan.weeks - 6)))
    rows.append(_case(
        "Business expenses $5,000 higher",
        replace(plan, expenses=money(plan.expenses + Decimal("5000"))),
    ))
    if plan.tax_percent != Decimal("12"):
        rows.append(_case("Set-aside percent at 12%", replace(plan, tax_percent=Decimal("12"))))
    if plan.tax_percent != Decimal("32"):
        rows.append(_case("Set-aside percent at 32%", replace(plan, tax_percent=Decimal("32"))))
    over_cap = plan.salary > plan.wage_base or solved.profit * SE_NET_FACTOR > plan.wage_base
    if over_cap and plan.wage_base < _NO_CAP:
        rows.append(_case(
            "Social Security tax with no wage-base cap",
            replace(plan, wage_base=_NO_CAP),
        ))
    return tuple(rows)


def _validate(plan: RateInput) -> list[str]:
    errors = []
    if not normalize_state(plan.state):
        errors.append("Choose a state of residence.")
    if plan.salary <= 0 or plan.salary > MAX_MONEY:
        errors.append("Enter a salary above zero, up to $5,000,000.")
    for label, amount in (
        ("Health premium from the paycheck", plan.job_health),
        ("Other costs of the job", plan.job_costs),
        ("Business expenses", plan.expenses),
        ("Health premium you would pay yourself", plan.freelance_health),
    ):
        if amount < 0 or amount > MAX_MONEY:
            errors.append(f"{label} must be from $0 to $5,000,000.")
    if plan.hours_per_week < 1 or plan.hours_per_week > 80:
        errors.append("Billable hours per week must be from 1 to 80.")
    if plan.weeks < 1 or plan.weeks > 52:
        errors.append("Billable weeks must be from 1 to 52.")
    if plan.tax_percent < 0 or plan.tax_percent > MAX_TAX:
        errors.append("The income-tax set-aside must be from 0 to 60 percent.")
    if plan.wage_base <= 0 or plan.wage_base > MAX_MONEY:
        errors.append("The Social Security wage base must be greater than zero.")
    if plan.current_rate < 0 or plan.current_rate > Decimal("10000"):
        errors.append("A current hourly rate must be from $0 to $10,000.")
    return errors


def analyze(plan: RateInput) -> RateResult:
    errors = _validate(plan)
    if errors:
        return RateResult(False, tuple(errors))
    checked = replace(plan, state=normalize_state(plan.state) or plan.state)
    wage = wage_side(
        checked.salary, checked.job_health, checked.job_costs, checked.tax_percent, checked.wage_base
    )
    hours = checked.hours_per_week * checked.weeks
    nothing = wage.spendable <= 0
    try:
        rate = solve_rate(
            wage.spendable, hours, checked.expenses, checked.freelance_health, checked.tax_percent, checked.wage_base
        )
    except ValueError as exc:
        return RateResult(False, (str(exc),))
    solved = freelance_from_rate(
        rate, hours, checked.expenses, checked.freelance_health, checked.tax_percent, checked.wage_base
    )
    current = None
    if checked.current_rate > 0:
        current = freelance_from_rate(
            checked.current_rate, hours, checked.expenses, checked.freelance_health,
            checked.tax_percent, checked.wage_base,
        )
    annual_set_aside = solved.se_tax + solved.income_set_aside
    return RateResult(
        True,
        (),
        checked,
        wage,
        solved,
        current,
        nothing,
        money(annual_set_aside / 12),
        money(annual_set_aside / 4),
        rate_cases(checked, solved),
    )


def build(raw: dict) -> RateResult:
    try:
        plan = RateInput(
            state=str(raw.get("state") or ""),
            salary=money(raw.get("salary", 0)),
            job_health=money(raw.get("job_health", 0)),
            job_costs=money(raw.get("job_costs", 0)),
            expenses=money(raw.get("expenses", 0)),
            freelance_health=money(raw.get("freelance_health", 0)),
            hours_per_week=int(raw.get("hours_per_week", 0)),
            weeks=int(raw.get("weeks", 0)),
            tax_percent=Decimal(str(raw.get("tax_percent", 0))).quantize(Decimal("1"), rounding=ROUND_HALF_UP),
            wage_base=money(raw.get("wage_base", 0)),
            current_rate=money(raw.get("current_rate", 0)),
        )
    except (TypeError, ValueError, ArithmeticError):
        return RateResult(False, ("Enter numbers only.",))
    return analyze(plan)


def plan_to_dict(plan: RateInput) -> dict:
    return {
        "state": plan.state,
        "salary": str(plan.salary),
        "job_health": str(plan.job_health),
        "job_costs": str(plan.job_costs),
        "expenses": str(plan.expenses),
        "freelance_health": str(plan.freelance_health),
        "hours_per_week": plan.hours_per_week,
        "weeks": plan.weeks,
        "tax_percent": str(plan.tax_percent),
        "wage_base": str(plan.wage_base),
        "current_rate": str(plan.current_rate),
    }


def plan_from_dict(payload: dict) -> RateInput:
    result = build(payload or {})
    if not result.ok or result.plan is None:
        raise ValueError("; ".join(result.errors) or "That rate check could not be read.")
    return result.plan


def rate_sentence(result: RateResult) -> str:
    assert result.solved is not None and result.plan is not None and result.wage is not None
    rate = result.solved.rate
    hours = result.plan.hours_per_week
    weeks = result.plan.weeks
    if result.salary_leaves_nothing:
        return (
            f"At a {result.plan.tax_percent}% set-aside, that salary does not leave spendable dollars. "
            f"${rate:,.2f} an hour covers the costs you typed and the tax percents on those costs, "
            f"over {hours} billable hours a week for {weeks} weeks."
        )
    return (
        f"${rate:,.2f} an hour leaves at least as much as the salary, "
        f"over {hours} billable hours a week for {weeks} weeks."
    )
