"""Counted-pay comparison of two offers from numbers the visitor types.

No network. Counted pay is salary, a bonus percent, a retirement match, other
employer cash, and a signing bonus kept for the whole stay, minus the health
premium and the commute cost typed for that offer. Income tax is not estimated.
The match is employer cash in that year. It is not an investment return.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP

from states import normalize_state

CENT = Decimal("0.01")
MAX_SALARY = Decimal("2000000")
MAX_CASH = Decimal("500000")
MAX_YEARS = 15


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _percent(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class RoleInput:
    nickname: str
    salary: Decimal
    bonus_percent: Decimal
    match_rate_percent: Decimal
    match_up_to_percent: Decimal
    other_cash: Decimal
    health_monthly: Decimal
    commute_days: int
    commute_cost: Decimal
    work_weeks: int
    hours_per_week: int
    signing_bonus: Decimal
    signing_keep_months: int
    raise_percent: Decimal


@dataclass(frozen=True)
class OfferPlan:
    state: str
    role_a: RoleInput
    role_b: RoleInput
    years: int


@dataclass(frozen=True)
class YearRow:
    year: int
    salary: Decimal
    bonus: Decimal
    match: Decimal
    other_cash: Decimal
    signing: Decimal
    health: Decimal
    commute: Decimal
    paycheck: Decimal
    counted: Decimal


@dataclass(frozen=True)
class RoleResult:
    nickname: str
    signing_kept: bool
    hourly: Decimal
    year_one: YearRow
    years: tuple[YearRow, ...]
    total: Decimal


@dataclass(frozen=True)
class WhatIf:
    label: str
    years: int
    a_total: Decimal
    b_total: Decimal
    gap: Decimal


@dataclass(frozen=True)
class OfferResult:
    ok: bool
    errors: tuple[str, ...]
    plan: OfferPlan | None = None
    role_a: RoleResult | None = None
    role_b: RoleResult | None = None
    gap_year_one: Decimal | None = None
    gap_total: Decimal | None = None
    what_ifs: tuple[WhatIf, ...] = ()


def _role(
    nickname: str = "Current role",
    salary: str = "0",
    bonus_percent: str = "0",
    match_rate_percent: str = "0",
    match_up_to_percent: str = "0",
    other_cash: str = "0",
    health_monthly: str = "0",
    commute_days: int = 0,
    commute_cost: str = "0",
    work_weeks: int = 48,
    hours_per_week: int = 40,
    signing_bonus: str = "0",
    signing_keep_months: int = 0,
    raise_percent: str = "0",
) -> RoleInput:
    return RoleInput(
        nickname=nickname,
        salary=money(salary),
        bonus_percent=_percent(bonus_percent),
        match_rate_percent=_percent(match_rate_percent),
        match_up_to_percent=_percent(match_up_to_percent),
        other_cash=money(other_cash),
        health_monthly=money(health_monthly),
        commute_days=int(commute_days),
        commute_cost=money(commute_cost),
        work_weeks=int(work_weeks),
        hours_per_week=int(hours_per_week),
        signing_bonus=money(signing_bonus),
        signing_keep_months=int(signing_keep_months),
        raise_percent=_percent(raise_percent),
    )


def make_sample(state: str = "TX") -> OfferPlan:
    """A current role and a new offer a visitor can check by hand.

    Current role: $92,000, 5% bonus, dollar-for-dollar match up to 4%,
    $210 a month for health, five commute days at $18, 42 hours, 48 weeks.
    New offer: $105,000, 10% bonus, 50% match up to 6% of salary, $1,200 of
    other employer cash, $90 a month for health, three commute days at $22,
    45 hours, an $8,000 signing bonus kept after 12 months.
    Both raises are 3%. The stay is 3 years.
    """
    return OfferPlan(
        state=normalize_state(state) or "TX",
        role_a=_role(
            "Current role",
            "92000",
            "5",
            "100",
            "4",
            "0",
            "210",
            5,
            "18",
            48,
            42,
            "0",
            0,
            "3",
        ),
        role_b=_role(
            "New offer",
            "105000",
            "10",
            "50",
            "6",
            "1200",
            "90",
            3,
            "22",
            48,
            45,
            "8000",
            12,
            "3",
        ),
        years=3,
    )


def _clean_nickname(value: str, default: str) -> tuple[str | None, str | None]:
    text = " ".join(str(value or "").split())
    if not text:
        return default, None
    if len(text) > 40:
        text = text[:40].rstrip()
    if re.search(r"\d{3}-\d{2}-\d{4}", text) or re.search(r"\d{8,}", text):
        return None, (
            f"{default}: that label looks like a Social Security number or a long account number. "
            "Use a short name such as Current role."
        )
    return text, None


def _role_errors(role: RoleInput) -> list[str]:
    name = role.nickname or "Offer"
    errors = []
    if role.salary < 0 or role.salary > MAX_SALARY:
        errors.append(f"{name}: base salary must be from $0 to $2,000,000.")
    if role.bonus_percent < 0 or role.bonus_percent > 100:
        errors.append(f"{name}: bonus percent must be from 0 to 100.")
    if role.match_rate_percent < 0 or role.match_rate_percent > 200:
        errors.append(f"{name}: the match rate must be from 0 to 200 percent.")
    if role.match_up_to_percent < 0 or role.match_up_to_percent > 100:
        errors.append(f"{name}: the match cap must be from 0 to 100 percent of salary.")
    if role.other_cash < 0 or role.other_cash > MAX_CASH:
        errors.append(f"{name}: other employer cash must be from $0 to $500,000.")
    if role.health_monthly < 0 or role.health_monthly > Decimal("10000"):
        errors.append(f"{name}: the monthly health premium must be from $0 to $10,000.")
    if role.commute_days < 0 or role.commute_days > 7:
        errors.append(f"{name}: commute days must be from 0 to 7.")
    if role.commute_cost < 0 or role.commute_cost > Decimal("500"):
        errors.append(f"{name}: commute cost per day must be from $0 to $500.")
    if role.work_weeks < 1 or role.work_weeks > 52:
        errors.append(f"{name}: weeks worked must be from 1 to 52.")
    if role.hours_per_week < 1 or role.hours_per_week > 80:
        errors.append(f"{name}: hours per week must be from 1 to 80.")
    if role.signing_bonus < 0 or role.signing_bonus > MAX_CASH:
        errors.append(f"{name}: the signing bonus must be from $0 to $500,000.")
    if role.signing_keep_months < 0 or role.signing_keep_months > 120:
        errors.append(f"{name}: months to keep a signing bonus must be from 0 to 120.")
    if role.raise_percent < 0 or role.raise_percent > 20:
        errors.append(f"{name}: the raise must be from 0 to 20 percent.")
    return errors


def _signing_kept(role: RoleInput, years: int) -> bool:
    if role.signing_bonus <= 0:
        return False
    return years * 12 >= role.signing_keep_months


def _year_row(role: RoleInput, year_index: int, signing_kept: bool) -> YearRow:
    factor = (Decimal(1) + role.raise_percent / Decimal(100)) ** year_index
    salary = money(role.salary * factor)
    bonus = money(salary * role.bonus_percent / Decimal(100))
    match = money(salary * role.match_up_to_percent / Decimal(100) * role.match_rate_percent / Decimal(100))
    health = money(role.health_monthly * 12)
    commute = money(Decimal(role.commute_days) * Decimal(role.work_weeks) * role.commute_cost)
    other = money(role.other_cash)
    signing = money(role.signing_bonus) if year_index == 0 and signing_kept else Decimal("0.00")
    paycheck = salary + bonus + signing - health - commute
    counted = paycheck + match + other
    return YearRow(
        year=year_index + 1,
        salary=salary,
        bonus=bonus,
        match=match,
        other_cash=other,
        signing=signing,
        health=health,
        commute=commute,
        paycheck=paycheck,
        counted=counted,
    )


def project_role(role: RoleInput, years: int) -> RoleResult:
    kept = _signing_kept(role, years)
    rows = tuple(_year_row(role, index, kept) for index in range(years))
    first = rows[0]
    hours = Decimal(role.hours_per_week * role.work_weeks)
    hourly = money((first.salary + first.bonus) / hours)
    return RoleResult(
        nickname=role.nickname,
        signing_kept=kept,
        hourly=hourly,
        year_one=first,
        years=rows,
        total=money(sum((row.counted for row in rows), Decimal("0"))),
    )


def _project(plan: OfferPlan) -> OfferResult:
    state = normalize_state(plan.state)
    errors: list[str] = []
    if not state:
        errors.append("Choose a state of residence.")
    if plan.years < 1 or plan.years > MAX_YEARS:
        errors.append(f"Compare 1 to {MAX_YEARS} years.")
    errors.extend(_role_errors(plan.role_a))
    errors.extend(_role_errors(plan.role_b))
    if plan.role_a.salary <= 0 and plan.role_b.salary <= 0:
        errors.append("Enter a base salary above zero for at least one offer.")
    if errors:
        return OfferResult(False, tuple(errors))
    checked = replace(plan, state=state)
    role_a = project_role(checked.role_a, checked.years)
    role_b = project_role(checked.role_b, checked.years)
    return OfferResult(
        True,
        (),
        checked,
        role_a,
        role_b,
        money(role_b.year_one.counted - role_a.year_one.counted),
        money(role_b.total - role_a.total),
        (),
    )


def _what_if(label: str, plan: OfferPlan) -> WhatIf:
    result = _project(plan)
    assert result.role_a is not None and result.role_b is not None and result.gap_total is not None
    return WhatIf(label, plan.years, result.role_a.total, result.role_b.total, result.gap_total)


def what_ifs(plan: OfferPlan) -> tuple[WhatIf, ...]:
    """Variations of the same offers. Each one changes one assumption."""
    rows = [
        _what_if("Bonus set to 0% on both", replace(
            plan,
            role_a=replace(plan.role_a, bonus_percent=Decimal("0.0")),
            role_b=replace(plan.role_b, bonus_percent=Decimal("0.0")),
        )),
        _what_if("Retirement match set to 0 on both", replace(
            plan,
            role_a=replace(plan.role_a, match_up_to_percent=Decimal("0.0")),
            role_b=replace(plan.role_b, match_up_to_percent=Decimal("0.0")),
        )),
        _what_if("Raises set to 0%", replace(
            plan,
            role_a=replace(plan.role_a, raise_percent=Decimal("0.0")),
            role_b=replace(plan.role_b, raise_percent=Decimal("0.0")),
        )),
    ]
    if plan.years != 1:
        rows.append(_what_if("If the stay is 1 year", replace(plan, years=1)))
    if plan.years != 5:
        rows.append(_what_if("If the stay is 5 years", replace(plan, years=5)))
    if plan.role_a.signing_bonus > 0 or plan.role_b.signing_bonus > 0:
        rows.append(_what_if("Signing bonuses left out", replace(
            plan,
            role_a=replace(plan.role_a, signing_bonus=Decimal("0.00")),
            role_b=replace(plan.role_b, signing_bonus=Decimal("0.00")),
        )))
    return tuple(rows)


def analyze(plan: OfferPlan) -> OfferResult:
    result = _project(plan)
    if not result.ok or result.plan is None:
        return result
    return replace(result, what_ifs=what_ifs(result.plan))


def _role_from_raw(raw: dict, default_name: str) -> tuple[RoleInput | None, list[str]]:
    nickname, nick_error = _clean_nickname(raw.get("nickname"), default_name)
    if nick_error:
        return None, [nick_error]
    try:
        role = RoleInput(
            nickname=nickname or default_name,
            salary=money(raw.get("salary", 0)),
            bonus_percent=_percent(raw.get("bonus_percent", 0)),
            match_rate_percent=_percent(raw.get("match_rate_percent", 0)),
            match_up_to_percent=_percent(raw.get("match_up_to_percent", 0)),
            other_cash=money(raw.get("other_cash", 0)),
            health_monthly=money(raw.get("health_monthly", 0)),
            commute_days=int(raw.get("commute_days", 0)),
            commute_cost=money(raw.get("commute_cost", 0)),
            work_weeks=int(raw.get("work_weeks", 48)),
            hours_per_week=int(raw.get("hours_per_week", 40)),
            signing_bonus=money(raw.get("signing_bonus", 0)),
            signing_keep_months=int(raw.get("signing_keep_months", 0)),
            raise_percent=_percent(raw.get("raise_percent", 0)),
        )
    except (TypeError, ValueError, ArithmeticError):
        return None, [f"{default_name}: enter numbers only."]
    return role, []


def build(raw: dict) -> OfferResult:
    errors: list[str] = []
    role_a, a_errors = _role_from_raw(raw.get("role_a") or {}, "Current role")
    role_b, b_errors = _role_from_raw(raw.get("role_b") or {}, "New offer")
    errors.extend(a_errors)
    errors.extend(b_errors)
    try:
        years = int(raw.get("years", 1))
    except (TypeError, ValueError):
        years = 0
        errors.append("Compare 1 to 15 years.")
    if errors or role_a is None or role_b is None:
        return OfferResult(False, tuple(errors or ["Enter both offers."]))
    return analyze(OfferPlan(
        state=str(raw.get("state") or ""),
        role_a=role_a,
        role_b=role_b,
        years=years,
    ))


def role_to_dict(role: RoleInput) -> dict:
    return {
        "nickname": role.nickname,
        "salary": str(role.salary),
        "bonus_percent": str(role.bonus_percent),
        "match_rate_percent": str(role.match_rate_percent),
        "match_up_to_percent": str(role.match_up_to_percent),
        "other_cash": str(role.other_cash),
        "health_monthly": str(role.health_monthly),
        "commute_days": role.commute_days,
        "commute_cost": str(role.commute_cost),
        "work_weeks": role.work_weeks,
        "hours_per_week": role.hours_per_week,
        "signing_bonus": str(role.signing_bonus),
        "signing_keep_months": role.signing_keep_months,
        "raise_percent": str(role.raise_percent),
    }


def plan_to_dict(plan: OfferPlan) -> dict:
    return {
        "state": plan.state,
        "years": plan.years,
        "role_a": role_to_dict(plan.role_a),
        "role_b": role_to_dict(plan.role_b),
    }


def plan_from_dict(payload: dict) -> OfferPlan:
    result = build(payload or {})
    if not result.ok or result.plan is None:
        raise ValueError("; ".join(result.errors) or "That comparison could not be read.")
    return result.plan


def gap_sentence(result: OfferResult) -> str:
    assert result.role_a is not None and result.role_b is not None
    gap = result.gap_total or Decimal("0")
    years = result.plan.years if result.plan else 0
    span = "1 year" if years == 1 else f"{years} years"
    a = result.role_a.nickname
    b = result.role_b.nickname
    if gap > 0:
        return f"Over {span}, {b} counts ${gap:,.2f} more than {a}."
    if gap < 0:
        return f"Over {span}, {a} counts ${abs(gap):,.2f} more than {b}."
    return f"Over {span}, the two offers count the same dollars."
