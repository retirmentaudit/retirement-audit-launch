"""Fixed-rate refinance arithmetic from numbers the visitor types.

No network. Principal and interest only. Monthly rate is APR / 12.
Interest each month is rounded to the cent. This is not a Loan Estimate.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

from states import normalize_state

CENT = Decimal("0.01")
APR_STEP = Decimal("0.001")
MAX_BALANCE = Decimal("2000000")
MAX_MONTHS = 480
MAX_EXTRA = Decimal("100000")
MAX_COSTS = Decimal("200000")


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _apr(value) -> Decimal:
    return Decimal(str(value)).quantize(APR_STEP, rounding=ROUND_HALF_UP)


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


@dataclass(frozen=True)
class RefinanceInput:
    balance: Decimal
    current_apr: Decimal
    remaining_months: int
    current_extra: Decimal
    new_apr: Decimal
    new_months: int
    new_extra: Decimal
    closing_costs: Decimal
    cash_at_closing: Decimal
    horizon_months: int
    start_year: int
    start_month: int
    state: str

    @property
    def rolled_costs(self) -> Decimal:
        return money(self.closing_costs - self.cash_at_closing)

    @property
    def new_principal(self) -> Decimal:
        return money(self.balance + self.rolled_costs)


@dataclass(frozen=True)
class MonthRow:
    index: int
    year: int
    month: int
    payment: Decimal
    interest: Decimal
    principal: Decimal
    balance: Decimal


@dataclass(frozen=True)
class LoanSchedule:
    principal: Decimal
    apr: Decimal
    term_months: int
    extra: Decimal
    scheduled_payment: Decimal
    months: int
    total_interest: Decimal
    total_paid: Decimal
    rows: tuple[MonthRow, ...]


@dataclass(frozen=True)
class Snapshot:
    month: int
    keep_obligation: Decimal
    refi_obligation: Decimal
    ahead: Decimal
    keep_interest: Decimal
    refi_interest: Decimal
    keep_balance: Decimal
    refi_balance: Decimal


@dataclass(frozen=True)
class WhatIf:
    label: str
    apr: Decimal
    months: int
    payment: Decimal
    true_breakeven_month: int | None
    horizon_ahead: Decimal


@dataclass(frozen=True)
class RefinanceResult:
    ok: bool
    errors: tuple[str, ...]
    plan: RefinanceInput | None
    keep: LoanSchedule | None
    refi: LoanSchedule | None
    simple_reason: str | None
    simple_breakeven_months: int | None
    true_breakeven_month: int | None
    horizon: Snapshot | None
    at_payoff: Snapshot | None

    @property
    def payment_savings(self) -> Decimal | None:
        if self.keep is None or self.refi is None:
            return None
        return money(self.keep.scheduled_payment - self.refi.scheduled_payment)


def scheduled_payment(principal: Decimal, apr_percent: Decimal, months: int) -> Decimal:
    """Standard fully amortizing payment, rounded half-up to the cent."""
    principal = money(principal)
    if months < 1:
        raise ValueError("months")
    if principal <= 0:
        return Decimal("0.00")
    if apr_percent <= 0:
        return money(principal / Decimal(months))
    rate = Decimal(apr_percent) / Decimal(100) / Decimal(12)
    growth = (Decimal(1) + rate) ** months
    raw = principal * rate * growth / (growth - Decimal(1))
    return money(raw)


def _add_months(year: int, month: int, offset: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + offset
    return index // 12, index % 12 + 1


def month_label(year: int | None, month: int | None) -> str:
    if not year or not month:
        return "—"
    return f"{MONTH_NAMES[month]} {year}"


def duration_label(months: int | None) -> str:
    if months is None:
        return "Not within 40 years"
    if months > MAX_MONTHS:
        return "More than 40 years"
    years, rest = divmod(int(months), 12)
    parts = []
    if years:
        parts.append(f"{years} year" + ("s" if years != 1 else ""))
    if rest or not parts:
        parts.append(f"{rest} month" + ("s" if rest != 1 else ""))
    return " ".join(parts)


def amortize(
    principal: Decimal,
    apr_percent: Decimal,
    months: int,
    extra: Decimal,
    start_year: int,
    start_month: int,
) -> LoanSchedule:
    """One fixed-rate loan. The last payment is whatever clears the balance."""
    principal = money(principal)
    extra = money(extra)
    payment = scheduled_payment(principal, apr_percent, months)
    rate = Decimal(0) if apr_percent <= 0 else Decimal(apr_percent) / Decimal(100) / Decimal(12)
    balance = principal
    rows: list[MonthRow] = []
    total_interest = Decimal("0.00")
    total_paid = Decimal("0.00")
    # The contractual last month pays any cents left from rounding, instead of adding a tiny extra month.
    for index in range(1, months + 1):
        if balance <= 0:
            break
        interest = money(balance * rate) if rate else Decimal("0.00")
        due = balance + interest
        room = payment + extra
        pay = due if index == months or due <= room else room
        principal_paid = pay - interest
        balance = balance - principal_paid
        year, month = _add_months(start_year, start_month, index - 1)
        rows.append(
            MonthRow(index, year, month, pay, interest, principal_paid, balance)
        )
        total_interest += interest
        total_paid += pay
        if balance <= 0:
            break
    return LoanSchedule(
        principal=principal,
        apr=_apr(apr_percent),
        term_months=months,
        extra=extra,
        scheduled_payment=payment,
        months=len(rows),
        total_interest=money(total_interest),
        total_paid=money(total_paid),
        rows=tuple(rows),
    )


def _sum_until(rows: tuple[MonthRow, ...], month: int, field: str) -> Decimal:
    total = Decimal("0.00")
    for row in rows:
        if row.index > month:
            break
        total += getattr(row, field)
    return total


def balance_at(schedule: LoanSchedule, month: int) -> Decimal:
    if month <= 0:
        return schedule.principal
    last = schedule.principal
    for row in schedule.rows:
        if row.index <= month:
            last = row.balance
        else:
            break
    return last


def obligation(schedule: LoanSchedule, month: int, upfront: Decimal) -> Decimal:
    """Cash already spent plus the balance still owed, in cents."""
    paid = _sum_until(schedule.rows, month, "payment") if month > 0 else Decimal("0.00")
    return money(upfront + paid + balance_at(schedule, month))


def interest_through(schedule: LoanSchedule, month: int) -> Decimal:
    if month <= 0:
        return Decimal("0.00")
    return money(_sum_until(schedule.rows, month, "interest"))


def _snapshot(keep: LoanSchedule, refi: LoanSchedule, month: int, cash: Decimal) -> Snapshot:
    keep_interest = interest_through(keep, month)
    refi_interest = interest_through(refi, month)
    keep_obligation = obligation(keep, month, Decimal("0.00"))
    refi_obligation = obligation(refi, month, cash)
    return Snapshot(
        month=month,
        keep_obligation=keep_obligation,
        refi_obligation=refi_obligation,
        ahead=money(keep_obligation - refi_obligation),
        keep_interest=keep_interest,
        refi_interest=refi_interest,
        keep_balance=balance_at(keep, month),
        refi_balance=balance_at(refi, month),
    )


def _simple(plan: RefinanceInput, savings: Decimal) -> tuple[str, int | None]:
    if savings <= 0:
        return "payment_not_lower", None
    if plan.closing_costs == 0:
        return "no_cost", 0
    if plan.cash_at_closing == 0:
        return "rolled_only", None
    months = int((plan.cash_at_closing / savings).to_integral_value(rounding=ROUND_CEILING))
    if plan.rolled_costs > 0:
        return "partial_cash", months
    return "cash", months


def _true_breakeven(keep: LoanSchedule, refi: LoanSchedule, cash: Decimal) -> int | None:
    limit = max(keep.months, refi.months)
    for month in range(1, limit + 1):
        if obligation(refi, month, cash) < obligation(keep, month, Decimal("0.00")):
            return month
    return None


def analyze(plan: RefinanceInput) -> RefinanceResult:
    keep = amortize(
        plan.balance, plan.current_apr, plan.remaining_months, plan.current_extra, plan.start_year, plan.start_month
    )
    refi = amortize(
        plan.new_principal, plan.new_apr, plan.new_months, plan.new_extra, plan.start_year, plan.start_month
    )
    savings = money(keep.scheduled_payment - refi.scheduled_payment)
    reason, simple_months = _simple(plan, savings)
    horizon_month = min(plan.horizon_months, max(keep.months, refi.months))
    return RefinanceResult(
        ok=True,
        errors=(),
        plan=plan,
        keep=keep,
        refi=refi,
        simple_reason=reason,
        simple_breakeven_months=simple_months,
        true_breakeven_month=_true_breakeven(keep, refi, plan.cash_at_closing),
        horizon=_snapshot(keep, refi, horizon_month, plan.cash_at_closing),
        at_payoff=_snapshot(keep, refi, max(keep.months, refi.months), plan.cash_at_closing),
    )


def _fail(errors: list[str]) -> RefinanceResult:
    return RefinanceResult(False, tuple(errors), None, None, None, None, None, None, None, None)


def _decimal(value, label: str, errors: list[str]) -> Decimal | None:
    try:
        return Decimal(str(value))
    except Exception:
        errors.append(f"{label} needs to be a number.")
        return None


def _bounds(amount: Decimal | None, label: str, low: Decimal, high: Decimal, errors: list[str]) -> Decimal | None:
    if amount is None:
        return None
    if amount < low or amount > high:
        errors.append(f"{label} needs to be between {low} and {high}.")
        return None
    return amount


def build(raw: dict) -> RefinanceResult:
    """Validate a form payload. A failed check does not run the schedule."""
    errors: list[str] = []
    state = normalize_state(str(raw.get("state") or ""))
    if not state:
        errors.append("Choose a state of residence.")
    balance = _decimal(raw.get("balance"), "Payoff balance", errors)
    if balance is not None and balance <= 0:
        errors.append("Enter a payoff balance above zero.")
        balance = None
    elif balance is not None and balance > MAX_BALANCE:
        errors.append("Payoff balance needs to be $2,000,000 or less.")
        balance = None
    current_apr = _bounds(_decimal(raw.get("current_apr"), "Current APR", errors), "Current APR", Decimal(0), Decimal(25), errors)
    new_apr = _bounds(_decimal(raw.get("new_apr"), "New APR", errors), "New APR", Decimal(0), Decimal(25), errors)
    remaining = raw.get("remaining_months")
    new_months = raw.get("new_months")
    horizon = raw.get("horizon_months")
    for label, value in (
        ("Months left on the current loan", remaining),
        ("New loan term", new_months),
        ("How long you expect to keep it", horizon),
    ):
        try:
            number = int(value)
        except (TypeError, ValueError):
            errors.append(f"{label} needs to be a whole number of months.")
            continue
        if number < 1 or number > MAX_MONTHS:
            errors.append(f"{label} needs to be between 1 and {MAX_MONTHS} months.")
    current_extra = _bounds(
        _decimal(raw.get("current_extra", 0), "Extra on the current loan", errors),
        "Extra on the current loan",
        Decimal(0),
        MAX_EXTRA,
        errors,
    )
    new_extra = _bounds(
        _decimal(raw.get("new_extra", 0), "Extra on the new loan", errors),
        "Extra on the new loan",
        Decimal(0),
        MAX_EXTRA,
        errors,
    )
    closing = _bounds(
        _decimal(raw.get("closing_costs", 0), "Closing costs", errors),
        "Closing costs",
        Decimal(0),
        MAX_COSTS,
        errors,
    )
    cash = _bounds(
        _decimal(raw.get("cash_at_closing", 0), "Cash at closing", errors),
        "Cash at closing",
        Decimal(0),
        MAX_COSTS,
        errors,
    )
    if closing is not None and cash is not None and cash > closing:
        errors.append("Cash at closing can't be more than the closing costs.")
    try:
        start_year = int(raw.get("start_year"))
        start_month = int(raw.get("start_month"))
    except (TypeError, ValueError):
        start_year, start_month = 0, 0
    if start_year < 2024 or start_year > 2100 or start_month < 1 or start_month > 12:
        errors.append("Choose the month the new payment would start.")
    if errors or balance is None or current_apr is None or new_apr is None or closing is None or cash is None:
        return _fail(errors)
    if current_extra is None or new_extra is None:
        return _fail(errors)
    plan = RefinanceInput(
        balance=money(balance),
        current_apr=_apr(current_apr),
        remaining_months=int(remaining),
        current_extra=money(current_extra),
        new_apr=_apr(new_apr),
        new_months=int(new_months),
        new_extra=money(new_extra),
        closing_costs=money(closing),
        cash_at_closing=money(cash),
        horizon_months=int(horizon),
        start_year=start_year,
        start_month=start_month,
        state=state or "",
    )
    return analyze(plan)


def _variant_row(label: str, plan: RefinanceInput) -> WhatIf:
    result = analyze(plan)
    assert result.refi is not None and result.horizon is not None
    return WhatIf(
        label=label,
        apr=plan.new_apr,
        months=plan.new_months,
        payment=result.refi.scheduled_payment,
        true_breakeven_month=result.true_breakeven_month,
        horizon_ahead=result.horizon.ahead,
    )


def rate_what_ifs(plan: RefinanceInput) -> tuple[WhatIf, ...]:
    """Same loan, with the typed rate moved by a quarter point. Not a quote."""
    rows = []
    for delta, label in (
        (Decimal("-0.500"), "0.50 point lower"),
        (Decimal("-0.250"), "0.25 point lower"),
        (Decimal("0"), "Rate you typed"),
        (Decimal("0.250"), "0.25 point higher"),
        (Decimal("0.500"), "0.50 point higher"),
    ):
        apr = _apr(plan.new_apr + delta)
        if apr < 0 or apr > 25:
            continue
        rows.append(_variant_row(label, replace(plan, new_apr=apr)))
    return tuple(rows)


def term_what_ifs(plan: RefinanceInput) -> tuple[WhatIf, ...]:
    """15-year and 30-year versions of the typed rate and costs."""
    rows = []
    for months, label in ((180, "15-year new loan"), (360, "30-year new loan")):
        tagged = label + (" (the term you typed)" if months == plan.new_months else "")
        rows.append(_variant_row(tagged, replace(plan, new_months=months)))
    return tuple(rows)


def make_sample(state: str = "TX") -> RefinanceInput:
    """A $320,000 balance at 7.25% with 26 years left, against a 6.125% 30-year refinance.

    Closing costs are $5,800, paid in cash. The horizon is 7 years.
    """
    return RefinanceInput(
        balance=Decimal("320000.00"),
        current_apr=Decimal("7.250"),
        remaining_months=312,
        current_extra=Decimal("0.00"),
        new_apr=Decimal("6.125"),
        new_months=360,
        new_extra=Decimal("0.00"),
        closing_costs=Decimal("5800.00"),
        cash_at_closing=Decimal("5800.00"),
        horizon_months=84,
        start_year=2027,
        start_month=1,
        state=normalize_state(state) or "TX",
    )


def plan_to_dict(plan: RefinanceInput) -> dict:
    return {
        "balance": str(plan.balance),
        "current_apr": str(plan.current_apr),
        "remaining_months": plan.remaining_months,
        "current_extra": str(plan.current_extra),
        "new_apr": str(plan.new_apr),
        "new_months": plan.new_months,
        "new_extra": str(plan.new_extra),
        "closing_costs": str(plan.closing_costs),
        "cash_at_closing": str(plan.cash_at_closing),
        "horizon_months": plan.horizon_months,
        "start_year": plan.start_year,
        "start_month": plan.start_month,
        "state": plan.state,
    }


def plan_from_dict(payload: dict) -> RefinanceInput:
    return RefinanceInput(
        balance=money(payload["balance"]),
        current_apr=_apr(payload["current_apr"]),
        remaining_months=int(payload["remaining_months"]),
        current_extra=money(payload.get("current_extra") or 0),
        new_apr=_apr(payload["new_apr"]),
        new_months=int(payload["new_months"]),
        new_extra=money(payload.get("new_extra") or 0),
        closing_costs=money(payload.get("closing_costs") or 0),
        cash_at_closing=money(payload.get("cash_at_closing") or 0),
        horizon_months=int(payload["horizon_months"]),
        start_year=int(payload["start_year"]),
        start_month=int(payload["start_month"]),
        state=normalize_state(str(payload.get("state") or "")) or "TX",
    )


def simple_break_even_text(result: RefinanceResult) -> str:
    reason = result.simple_reason
    months = result.simple_breakeven_months
    if reason == "payment_not_lower":
        return "The new payment is not lower, so there is no payment break-even."
    if reason == "no_cost":
        return "No closing costs were entered. On the payment alone, the new loan is ahead from the first month."
    if reason == "rolled_only":
        return "Closing costs are added to the new balance, so cash divided by the payment difference does not apply."
    label = duration_label(months)
    if reason == "partial_cash":
        return (
            f"Cash at closing divided by the payment difference is {label}. "
            "Costs added to the balance are not in that count."
        )
    return f"Cash at closing divided by the payment difference is {label}."
