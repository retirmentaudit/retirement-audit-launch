"""Payoff arithmetic for balances the visitor types.

No network. This is a worksheet: monthly rate = APR / 12, rounded to the cent.
It is not a credit-card statement, and it does not contact any creditor.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from states import normalize_state

CENT = Decimal("0.01")
MAX_MONTHS = 600
MAX_DEBTS = 6
MAX_BALANCE = Decimal("2000000")
METHODS = ("minimum", "avalanche", "snowball")
METHOD_LABELS = {
    "minimum": "Minimum only",
    "avalanche": "Avalanche",
    "snowball": "Snowball",
}
MONTH_NAMES = (
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _rate(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Debt:
    name: str
    balance: Decimal
    apr: Decimal
    minimum: Decimal


@dataclass(frozen=True)
class PlanInput:
    debts: tuple[Debt, ...]
    extra_payment: Decimal
    start_year: int
    start_month: int
    state: str


@dataclass(frozen=True)
class MonthRow:
    index: int
    year: int
    month: int
    payment: Decimal
    interest: Decimal
    principal: Decimal
    balance: Decimal
    cleared: tuple[str, ...]


@dataclass(frozen=True)
class MethodResult:
    method: str
    months: int | None
    payoff_year: int | None
    payoff_month: int | None
    total_interest: Decimal
    total_paid: Decimal
    pays_off: bool
    stalled: bool
    remaining: Decimal
    schedule: tuple[MonthRow, ...]
    payoff_order: tuple[str, ...]
    shortfalls: tuple[str, ...]


@dataclass(frozen=True)
class Comparison:
    ok: bool
    errors: tuple[str, ...]
    plan: PlanInput | None
    methods: dict[str, MethodResult]
    focus: str | None

    def focus_result(self) -> MethodResult | None:
        if not self.focus:
            return None
        return self.methods.get(self.focus)


class _Run:
    def __init__(self, debt: Debt):
        self.name = debt.name
        self.balance = debt.balance
        self.apr = debt.apr
        self.minimum = debt.minimum
        self.cleared = False


def _add_months(year: int, month: int, offset: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + offset
    return index // 12, index % 12 + 1


def month_label(year: int | None, month: int | None) -> str:
    if not year or not month:
        return "Not within 50 years"
    return f"{MONTH_NAMES[month]} {year}"


def duration_label(months: int | None) -> str:
    if months is None:
        return "Not within 50 years"
    years, rest = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} year" + ("s" if years != 1 else ""))
    if rest or not parts:
        parts.append(f"{rest} month" + ("s" if rest != 1 else ""))
    return " ".join(parts)


def _monthly_interest(balance: Decimal, apr: Decimal) -> Decimal:
    if balance <= 0 or apr <= 0:
        return Decimal("0.00")
    return money(balance * apr / Decimal(100) / Decimal(12))


def _priority(active: list[_Run], method: str) -> list[_Run]:
    if method == "avalanche":
        return sorted(active, key=lambda row: (-row.apr, row.balance, row.name))
    if method == "snowball":
        return sorted(active, key=lambda row: (row.balance, -row.apr, row.name))
    return list(active)


def _shortfalls(debts: tuple[Debt, ...]) -> tuple[str, ...]:
    names = []
    for debt in debts:
        if debt.minimum < _monthly_interest(debt.balance, debt.apr):
            names.append(debt.name)
    return tuple(names)


def simulate(plan: PlanInput, method: str) -> MethodResult:
    """One path. Avalanche and snowball roll a cleared minimum into later months.

    Minimum only does not roll, and it ignores the extra amount, so it is the baseline.
    """
    if method not in METHODS:
        raise ValueError(method)
    runs = [_Run(debt) for debt in plan.debts]
    shortfalls = _shortfalls(plan.debts)
    rolled = Decimal("0.00")
    schedule: list[MonthRow] = []
    total_interest = Decimal("0.00")
    total_paid = Decimal("0.00")
    order: list[str] = []
    start_total = money(sum((debt.balance for debt in plan.debts), Decimal("0")))
    months_without_progress = 0

    for index in range(1, MAX_MONTHS + 1):
        active = [row for row in runs if row.balance > 0]
        if not active:
            break
        before = {id(row): row.balance for row in active}
        month_interest = Decimal("0.00")
        for row in active:
            interest = _monthly_interest(row.balance, row.apr)
            row.balance = money(row.balance + interest)
            month_interest += interest
        month_paid = Decimal("0.00")
        for row in active:
            pay = min(row.minimum, row.balance)
            row.balance = money(row.balance - pay)
            month_paid += pay
        if method != "minimum":
            pool = money(plan.extra_payment + rolled)
            for row in _priority(active, method):
                if pool <= 0:
                    break
                if row.balance <= 0:
                    continue
                pay = min(pool, row.balance)
                row.balance = money(row.balance - pay)
                pool = money(pool - pay)
                month_paid += pay
        newly: list[str] = []
        for row in active:
            if row.balance <= 0 and not row.cleared:
                row.cleared = True
                row.balance = Decimal("0.00")
                newly.append(row.name)
                order.append(row.name)
                if method != "minimum":
                    rolled = money(rolled + row.minimum)
        total_interest = money(total_interest + month_interest)
        total_paid = money(total_paid + month_paid)
        remaining = money(sum((row.balance for row in runs), Decimal("0")))
        year, month_no = _add_months(plan.start_year, plan.start_month, index - 1)
        principal = money(month_paid - month_interest)
        schedule.append(
            MonthRow(
                index=index,
                year=year,
                month=month_no,
                payment=month_paid,
                interest=month_interest,
                principal=principal,
                balance=remaining,
                cleared=tuple(newly),
            )
        )
        progressed = any(row.balance < before[id(row)] for row in active)
        months_without_progress = 0 if progressed else months_without_progress + 1
        if remaining <= 0:
            return MethodResult(
                method=method,
                months=index,
                payoff_year=year,
                payoff_month=month_no,
                total_interest=total_interest,
                total_paid=total_paid,
                pays_off=True,
                stalled=False,
                remaining=Decimal("0.00"),
                schedule=tuple(schedule),
                payoff_order=tuple(order),
                shortfalls=shortfalls,
            )
        # If no balance falls for three years, a later rollover cannot start.
        # Stop instead of compounding that growing balance out to 50 years.
        if months_without_progress >= 36:
            return MethodResult(
                method=method,
                months=None,
                payoff_year=None,
                payoff_month=None,
                total_interest=total_interest,
                total_paid=total_paid,
                pays_off=False,
                stalled=True,
                remaining=remaining,
                schedule=tuple(schedule),
                payoff_order=tuple(order),
                shortfalls=shortfalls,
            )

    remaining = money(sum((row.balance for row in runs), Decimal("0")))
    return MethodResult(
        method=method,
        months=None,
        payoff_year=None,
        payoff_month=None,
        total_interest=total_interest,
        total_paid=total_paid,
        pays_off=False,
        stalled=remaining > start_total,
        remaining=remaining,
        schedule=tuple(schedule),
        payoff_order=tuple(order),
        shortfalls=shortfalls,
    )


def _focus(methods: dict[str, MethodResult]) -> str | None:
    """Avalanche when it costs the same or less. Snowball only when avalanche does not finish."""
    avalanche = methods["avalanche"]
    snowball = methods["snowball"]
    if avalanche.pays_off and snowball.pays_off:
        if snowball.total_interest < avalanche.total_interest:
            return "snowball"
        if snowball.total_interest == avalanche.total_interest and (snowball.months or 0) < (avalanche.months or 0):
            return "snowball"
        return "avalanche"
    if avalanche.pays_off:
        return "avalanche"
    if snowball.pays_off:
        return "snowball"
    return None


def interest_saved(comparison: Comparison, method: str) -> Decimal | None:
    """Interest below the minimum-only path, when both paths clear the balances."""
    if not comparison.ok:
        return None
    baseline = comparison.methods["minimum"]
    other = comparison.methods[method]
    if not baseline.pays_off or not other.pays_off:
        return None
    return money(baseline.total_interest - other.total_interest)


def extra_scenarios(plan: PlanInput, method: str) -> tuple[dict, ...]:
    """Same payoff order at the typed extra amount and three higher amounts."""
    if method not in ("avalanche", "snowball"):
        method = "avalanche"
    amounts = []
    for bump in (Decimal("0"), Decimal("50"), Decimal("100"), Decimal("200")):
        amount = money(plan.extra_payment + bump)
        if amount not in amounts and amount <= Decimal("100000"):
            amounts.append(amount)
    rows = []
    for amount in amounts:
        alt = PlanInput(plan.debts, amount, plan.start_year, plan.start_month, plan.state)
        result = simulate(alt, method)
        rows.append(
            {
                "extra": amount,
                "months": result.months,
                "interest": result.total_interest,
                "pays_off": result.pays_off,
                "payoff_year": result.payoff_year,
                "payoff_month": result.payoff_month,
            }
        )
    return tuple(rows)


def _unique_names(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for name in names:
        count = seen.get(name, 0) + 1
        seen[name] = count
        out.append(name if count == 1 else f"{name} ({count})")
    return out


def _looks_like_account_number(name: str) -> bool:
    digits = re.sub(r"\D", "", name)
    return len(digits) >= 12


def build_plan(
    debts: list[dict],
    extra_payment,
    start_year: int,
    start_month: int,
    state: str | None,
) -> Comparison:
    errors: list[str] = []
    code = normalize_state(state)
    if not code:
        errors.append("Choose a US state of residence. The math does not use it.")
    try:
        extra = money(extra_payment or 0)
    except Exception:
        extra = Decimal("-1")
    if extra < 0 or extra > Decimal("100000"):
        errors.append("Extra monthly amount must be between $0 and $100,000.")
    if not isinstance(start_month, int) or not 1 <= start_month <= 12:
        errors.append("Choose a start month.")
    if not isinstance(start_year, int) or not 2024 <= start_year <= 2100:
        errors.append("Start year must be between 2024 and 2100.")

    cleaned: list[Debt] = []
    raw_names: list[str] = []
    for index, row in enumerate(debts or [], start=1):
        try:
            balance = money(row.get("balance") or 0)
        except Exception:
            balance = Decimal("-1")
        if balance == 0:
            continue
        if balance < 0 or balance > MAX_BALANCE:
            errors.append(f"Row {index}: balance must be between $0.01 and $2,000,000.")
            continue
        name = str(row.get("name") or "").strip()
        if not name:
            name = f"Balance {index}"
        if len(name) > 40:
            errors.append(f"Row {index}: nickname must be 40 characters or fewer.")
        if _looks_like_account_number(name):
            errors.append(f"Row {index}: use a nickname, not a card or account number.")
        try:
            apr = _rate(row.get("apr") or 0)
        except Exception:
            apr = Decimal("-1")
        if apr < 0 or apr > Decimal("99.99"):
            errors.append(f"Row {index}: APR must be between 0 and 99.99.")
        try:
            minimum = money(row.get("minimum") or 0)
        except Exception:
            minimum = Decimal("-1")
        if minimum < 0 or minimum > Decimal("100000"):
            errors.append(f"Row {index}: minimum payment must be between $0 and $100,000.")
        raw_names.append(name[:40])
        cleaned.append(Debt(name[:40], balance, apr if 0 <= apr <= Decimal("99.99") else Decimal("0"), minimum))

    if not cleaned and not any("balance" in item for item in errors):
        errors.append("Enter at least one balance above $0.")
    if len(cleaned) > MAX_DEBTS:
        errors.append(f"This worksheet compares up to {MAX_DEBTS} balances.")
    if cleaned and extra == 0 and all(debt.minimum == 0 for debt in cleaned):
        errors.append("Enter a minimum or an extra monthly amount above $0.")

    if errors:
        return Comparison(False, tuple(errors), None, {}, None)

    names = _unique_names(raw_names)
    debts_typed = tuple(
        Debt(name, debt.balance, debt.apr, debt.minimum) for name, debt in zip(names, cleaned)
    )
    plan = PlanInput(debts_typed, extra, int(start_year), int(start_month), code or "")
    methods = {method: simulate(plan, method) for method in METHODS}
    return Comparison(True, (), plan, methods, _focus(methods))


def plan_to_dict(plan: PlanInput) -> dict:
    return {
        "state": plan.state,
        "extra_payment": str(plan.extra_payment),
        "start_year": plan.start_year,
        "start_month": plan.start_month,
        "debts": [
            {"name": debt.name, "balance": str(debt.balance), "apr": str(debt.apr), "minimum": str(debt.minimum)}
            for debt in plan.debts
        ],
    }


def plan_from_dict(payload: dict) -> PlanInput:
    debts = tuple(
        Debt(
            name=str(row["name"]),
            balance=money(row["balance"]),
            apr=_rate(row["apr"]),
            minimum=money(row["minimum"]),
        )
        for row in payload.get("debts") or []
    )
    return PlanInput(
        debts=debts,
        extra_payment=money(payload.get("extra_payment") or 0),
        start_year=int(payload.get("start_year") or 2026),
        start_month=int(payload.get("start_month") or 1),
        state=str(payload.get("state") or ""),
    )


def make_sample(state: str = "TX") -> PlanInput:
    """A three-balance example. Rates are illustrations, not offers."""
    code = normalize_state(state) or "TX"
    return PlanInput(
        debts=(
            Debt("Store card", Decimal("1800.00"), Decimal("24.99"), Decimal("45.00")),
            Debt("Rewards card", Decimal("4200.00"), Decimal("19.99"), Decimal("105.00")),
            Debt("Medical bill", Decimal("2400.00"), Decimal("0.00"), Decimal("100.00")),
        ),
        extra_payment=Decimal("150.00"),
        start_year=2026,
        start_month=12,
        state=code,
    )


def sample_rows(state: str = "TX") -> list[dict]:
    plan = make_sample(state)
    return [
        {"name": debt.name, "balance": debt.balance, "apr": debt.apr, "minimum": debt.minimum}
        for debt in plan.debts
    ]
