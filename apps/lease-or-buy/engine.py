"""Lease-versus-buy arithmetic from a quote the visitor types.

No network. The lease payment is monthly depreciation plus a rent charge.
The rent charge uses the industry money-factor convention, APR percent / 2400.
That convention is not a legal APR. Tax is the visitor's rate, not a filing figure.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP

from states import normalize_state

CENT = Decimal("0.01")
APR_STEP = Decimal("0.001")
MAX_PRICE = Decimal("300000")
MF_STEP = Decimal("0.00000001")


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _apr(value) -> Decimal:
    return Decimal(str(value)).quantize(APR_STEP, rounding=ROUND_HALF_UP)


def money_factor(apr_percent: Decimal) -> Decimal:
    """Industry shortcut: money factor ≈ APR percent / 2400. 6% → 0.0025."""
    return (Decimal(apr_percent) / Decimal(2400)).quantize(MF_STEP, rounding=ROUND_HALF_UP)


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
class LeaseInput:
    nickname: str
    msrp: Decimal
    selling_price: Decimal
    lease_months: int
    lease_apr: Decimal
    residual_percent: Decimal
    cap_reduction: Decimal
    acquisition_fee: Decimal
    disposition_fee: Decimal
    miles_allowed: int
    miles_expected: int
    overage_cents: Decimal
    buy_apr: Decimal
    buy_months: int
    buy_down: Decimal
    buy_fees: Decimal
    tax_percent: Decimal
    depreciation_percent: Decimal
    opportunity_percent: Decimal
    selling_cost: Decimal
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


@dataclass(frozen=True)
class LeaseQuote:
    money_factor: Decimal
    residual: Decimal
    adjusted_cap: Decimal
    depreciation: Decimal
    rent_charge: Decimal
    base_payment: Decimal
    monthly_tax: Decimal
    payment: Decimal
    due_at_signing: Decimal
    overage: Decimal
    end_charges: Decimal
    total_of_payments: Decimal
    total_cash: Decimal


@dataclass(frozen=True)
class BuyQuote:
    sales_tax: Decimal
    amount_financed: Decimal
    scheduled_payment: Decimal
    months: int
    total_interest: Decimal
    payments_in_window: Decimal
    remaining_balance: Decimal
    resale: Decimal
    equity: Decimal
    rows: tuple[MonthRow, ...]


@dataclass(frozen=True)
class WhatIf:
    label: str
    lease_net: Decimal
    buy_net: Decimal
    lower: str
    gap: Decimal


@dataclass(frozen=True)
class LeaseResult:
    ok: bool
    errors: tuple[str, ...]
    plan: LeaseInput | None
    lease: LeaseQuote | None
    buy: BuyQuote | None
    opportunity_cost: Decimal | None
    opportunity_on: str | None
    lease_net: Decimal | None
    buy_net: Decimal | None
    lower: str | None
    gap: Decimal | None


def month_label(year: int | None, month: int | None) -> str:
    if not year or not month:
        return "—"
    return f"{MONTH_NAMES[month]} {year}"


def duration_label(months: int | None) -> str:
    if months is None:
        return "—"
    years, rest = divmod(int(months), 12)
    parts = []
    if years:
        parts.append(f"{years} year" + ("s" if years != 1 else ""))
    if rest or not parts:
        parts.append(f"{rest} month" + ("s" if rest != 1 else ""))
    return " ".join(parts)


def scheduled_payment(principal: Decimal, apr_percent: Decimal, months: int) -> Decimal:
    principal = money(principal)
    if principal <= 0 or months < 1:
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


def amortize(
    principal: Decimal,
    apr_percent: Decimal,
    months: int,
    start_year: int,
    start_month: int,
) -> tuple[MonthRow, ...]:
    if principal <= 0:
        return ()
    payment = scheduled_payment(principal, apr_percent, months)
    rate = Decimal(0) if apr_percent <= 0 else Decimal(apr_percent) / Decimal(100) / Decimal(12)
    balance = money(principal)
    rows: list[MonthRow] = []
    for index in range(1, months + 1):
        if balance <= 0:
            break
        interest = money(balance * rate) if rate else Decimal("0.00")
        due = balance + interest
        pay = due if index == months or due <= payment else payment
        balance = balance - (pay - interest)
        year, month = _add_months(start_year, start_month, index - 1)
        rows.append(MonthRow(index, year, month, pay, interest, pay - interest, balance))
        if balance <= 0:
            break
    return tuple(rows)


def resale_value(price: Decimal, annual_percent: Decimal, months: int) -> Decimal:
    """Compound decline: price × (1 − annual percent) ^ (months / 12). Not a buyer’s offer."""
    if annual_percent <= 0 or months <= 0:
        return money(price)
    if annual_percent >= 100:
        return Decimal("0.00")
    factor = (Decimal(1) - Decimal(annual_percent) / Decimal(100)) ** (Decimal(months) / Decimal(12))
    return money(Decimal(price) * factor)


def foregone_growth(cash: Decimal, annual_percent: Decimal, months: int) -> Decimal:
    """Growth of a lump sum at annual percent / 12, compounded monthly. An assumption, not a forecast."""
    if cash <= 0 or annual_percent <= 0 or months <= 0:
        return Decimal("0.00")
    rate = Decimal(annual_percent) / Decimal(100) / Decimal(12)
    future = Decimal(cash) * (Decimal(1) + rate) ** months
    return money(future - Decimal(cash))


def _lease_quote(plan: LeaseInput) -> LeaseQuote:
    factor = money_factor(plan.lease_apr)
    residual = money(plan.msrp * plan.residual_percent / Decimal(100))
    adjusted = money(plan.selling_price - plan.cap_reduction + plan.acquisition_fee)
    depreciation = money((adjusted - residual) / Decimal(plan.lease_months))
    rent = money((adjusted + residual) * factor)
    base = money(depreciation + rent)
    monthly_tax = money(base * plan.tax_percent / Decimal(100))
    payment = money(base + monthly_tax)
    extra_miles = max(0, plan.miles_expected - plan.miles_allowed)
    overage = money(
        Decimal(extra_miles) * Decimal(plan.lease_months) / Decimal(12) * plan.overage_cents / Decimal(100)
    )
    end_charges = money(plan.disposition_fee + overage)
    total_of_payments = money(payment * Decimal(plan.lease_months))
    total_cash = money(total_of_payments + plan.cap_reduction + end_charges)
    due = money(plan.cap_reduction + payment)
    return LeaseQuote(
        money_factor=factor,
        residual=residual,
        adjusted_cap=adjusted,
        depreciation=depreciation,
        rent_charge=rent,
        base_payment=base,
        monthly_tax=monthly_tax,
        payment=payment,
        due_at_signing=due,
        overage=overage,
        end_charges=end_charges,
        total_of_payments=total_of_payments,
        total_cash=total_cash,
    )


def _buy_quote(plan: LeaseInput) -> BuyQuote:
    sales_tax = money(plan.selling_price * plan.tax_percent / Decimal(100))
    amount = money(plan.selling_price - plan.buy_down + sales_tax + plan.buy_fees)
    rows = amortize(amount, plan.buy_apr, plan.buy_months, plan.start_year, plan.start_month)
    payment = rows[0].payment if rows else Decimal("0.00")
    window = [row for row in rows if row.index <= plan.lease_months]
    payments = money(sum((row.payment for row in window), Decimal("0.00")))
    if window:
        remaining = window[-1].balance
    else:
        remaining = amount
    interest = money(sum((row.interest for row in rows), Decimal("0.00")))
    resale = resale_value(plan.selling_price, plan.depreciation_percent, plan.lease_months)
    equity = money(resale - remaining - plan.selling_cost)
    return BuyQuote(
        sales_tax=sales_tax,
        amount_financed=amount,
        scheduled_payment=payment if amount > 0 else Decimal("0.00"),
        months=len(rows),
        total_interest=interest,
        payments_in_window=payments,
        remaining_balance=remaining,
        resale=resale,
        equity=equity,
        rows=rows,
    )


def _lower(lease_net: Decimal, buy_net: Decimal) -> tuple[str, Decimal]:
    if lease_net < buy_net:
        return "lease", money(buy_net - lease_net)
    if buy_net < lease_net:
        return "buy", money(lease_net - buy_net)
    return "tie", Decimal("0.00")


def analyze(plan: LeaseInput) -> LeaseResult:
    lease = _lease_quote(plan)
    buy = _buy_quote(plan)
    if plan.buy_down > lease.due_at_signing:
        opportunity = foregone_growth(plan.buy_down - lease.due_at_signing, plan.opportunity_percent, plan.lease_months)
        on = "buy"
    elif lease.due_at_signing > plan.buy_down:
        opportunity = foregone_growth(lease.due_at_signing - plan.buy_down, plan.opportunity_percent, plan.lease_months)
        on = "lease"
    else:
        opportunity = Decimal("0.00")
        on = "neither"
    lease_net = money(lease.total_cash + (opportunity if on == "lease" else 0))
    buy_net = money(plan.buy_down + buy.payments_in_window - buy.equity + (opportunity if on == "buy" else 0))
    lower, gap = _lower(lease_net, buy_net)
    return LeaseResult(
        ok=True,
        errors=(),
        plan=plan,
        lease=lease,
        buy=buy,
        opportunity_cost=opportunity,
        opportunity_on=on,
        lease_net=lease_net,
        buy_net=buy_net,
        lower=lower,
        gap=gap,
    )


def _fail(errors: list[str]) -> LeaseResult:
    return LeaseResult(False, tuple(errors), None, None, None, None, None, None, None, None, None)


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


def build(raw: dict) -> LeaseResult:
    errors: list[str] = []
    state = normalize_state(str(raw.get("state") or ""))
    if not state:
        errors.append("Choose a state of residence.")
    nickname = str(raw.get("nickname") or "").strip() or "This car"
    if len(nickname) > 40:
        errors.append("Keep the nickname to 40 characters.")
    msrp = _decimal(raw.get("msrp"), "MSRP", errors)
    price = _decimal(raw.get("selling_price"), "Selling price", errors)
    if price is not None and price <= 0:
        errors.append("Enter a selling price above zero.")
        price = None
    elif price is not None and price > MAX_PRICE:
        errors.append("Selling price needs to be $300,000 or less.")
        price = None
    if msrp is not None and msrp <= 0:
        errors.append("Enter an MSRP above zero.")
        msrp = None
    elif msrp is not None and msrp > MAX_PRICE:
        errors.append("MSRP needs to be $300,000 or less.")
        msrp = None
    if msrp is not None and price is not None and msrp < price:
        errors.append("MSRP needs to be at least the selling price. Residual value is a percent of MSRP.")
    lease_apr = _bounds(_decimal(raw.get("lease_apr"), "Lease APR", errors), "Lease APR", Decimal(0), Decimal(25), errors)
    buy_apr = _bounds(_decimal(raw.get("buy_apr"), "Loan APR", errors), "Loan APR", Decimal(0), Decimal(25), errors)
    residual = _bounds(
        _decimal(raw.get("residual_percent"), "Residual percent", errors),
        "Residual percent",
        Decimal(1),
        Decimal(90),
        errors,
    )
    cap = _bounds(_decimal(raw.get("cap_reduction", 0), "Lease cash due", errors), "Lease cash due", Decimal(0), MAX_PRICE, errors)
    acquisition = _bounds(
        _decimal(raw.get("acquisition_fee", 0), "Acquisition fee", errors),
        "Acquisition fee",
        Decimal(0),
        Decimal("5000"),
        errors,
    )
    disposition = _bounds(
        _decimal(raw.get("disposition_fee", 0), "Disposition fee", errors),
        "Disposition fee",
        Decimal(0),
        Decimal("5000"),
        errors,
    )
    buy_down = _bounds(_decimal(raw.get("buy_down", 0), "Loan down payment", errors), "Loan down payment", Decimal(0), MAX_PRICE, errors)
    buy_fees = _bounds(_decimal(raw.get("buy_fees", 0), "Loan fees", errors), "Loan fees", Decimal(0), Decimal("20000"), errors)
    tax = _bounds(_decimal(raw.get("tax_percent", 0), "Sales tax percent", errors), "Sales tax percent", Decimal(0), Decimal(15), errors)
    depreciation = _bounds(
        _decimal(raw.get("depreciation_percent", 0), "Depreciation percent", errors),
        "Depreciation percent",
        Decimal(0),
        Decimal(40),
        errors,
    )
    opportunity = _bounds(
        _decimal(raw.get("opportunity_percent", 0), "Assumed return", errors),
        "Assumed return",
        Decimal(0),
        Decimal(15),
        errors,
    )
    selling_cost = _bounds(
        _decimal(raw.get("selling_cost", 0), "Cost to sell", errors),
        "Cost to sell",
        Decimal(0),
        Decimal("20000"),
        errors,
    )
    try:
        lease_months = int(raw.get("lease_months"))
        buy_months = int(raw.get("buy_months"))
        miles_allowed = int(raw.get("miles_allowed"))
        miles_expected = int(raw.get("miles_expected"))
    except (TypeError, ValueError):
        errors.append("Term and miles need to be whole numbers.")
        lease_months = buy_months = miles_allowed = miles_expected = -1
    if not 12 <= lease_months <= 60:
        errors.append("Lease term needs to be between 12 and 60 months.")
    if not 12 <= buy_months <= 84:
        errors.append("Loan term needs to be between 12 and 84 months.")
    if miles_allowed < 0 or miles_allowed > 100000 or miles_expected < 0 or miles_expected > 100000:
        errors.append("Miles need to be between 0 and 100,000 a year.")
    overage_cents = _bounds(
        _decimal(raw.get("overage_cents", 0), "Mileage charge", errors),
        "Mileage charge",
        Decimal(0),
        Decimal(100),
        errors,
    )
    try:
        start_year = int(raw.get("start_year"))
        start_month = int(raw.get("start_month"))
    except (TypeError, ValueError):
        start_year, start_month = 0, 0
    if start_year < 2024 or start_year > 2100 or start_month < 1 or start_month > 12:
        errors.append("Choose the month the payments would start.")
    pieces = (
        msrp, price, lease_apr, buy_apr, residual, cap, acquisition, disposition,
        buy_down, buy_fees, tax, depreciation, opportunity, selling_cost, overage_cents,
    )
    if errors or any(piece is None for piece in pieces) or not state:
        return _fail(errors)
    assert price is not None and cap is not None and acquisition is not None and residual is not None and msrp is not None
    adjusted = price - cap + acquisition
    residual_value = msrp * residual / Decimal(100)
    if adjusted <= 0:
        errors.append("The lease cash due is large enough that nothing is left to finance. Lower it.")
    elif residual_value >= adjusted:
        errors.append("The residual is at least the amount being financed. Check the residual percent and the cash due.")
    assert buy_down is not None and tax is not None and buy_fees is not None
    amount = price - buy_down + (price * tax / Decimal(100)) + buy_fees
    if amount < 0:
        errors.append("The loan down payment is larger than the car, tax, and fees.")
    if errors:
        return _fail(errors)
    plan = LeaseInput(
        nickname=nickname[:40],
        msrp=money(msrp),
        selling_price=money(price),
        lease_months=lease_months,
        lease_apr=_apr(lease_apr),
        residual_percent=_apr(residual),
        cap_reduction=money(cap),
        acquisition_fee=money(acquisition),
        disposition_fee=money(disposition),
        miles_allowed=miles_allowed,
        miles_expected=miles_expected,
        overage_cents=money(overage_cents),
        buy_apr=_apr(buy_apr),
        buy_months=buy_months,
        buy_down=money(buy_down),
        buy_fees=money(buy_fees),
        tax_percent=_apr(tax),
        depreciation_percent=_apr(depreciation),
        opportunity_percent=_apr(opportunity),
        selling_cost=money(selling_cost),
        start_year=start_year,
        start_month=start_month,
        state=state,
    )
    return analyze(plan)


def _what_if(label: str, plan: LeaseInput) -> WhatIf:
    result = analyze(plan)
    assert result.lease_net is not None and result.buy_net is not None and result.lower is not None and result.gap is not None
    return WhatIf(label, result.lease_net, result.buy_net, result.lower, result.gap)


def depreciation_what_ifs(plan: LeaseInput) -> tuple[WhatIf, ...]:
    percents = {Decimal("10"), Decimal("15"), Decimal("20"), plan.depreciation_percent}
    rows = []
    for percent in sorted(percents):
        shown = f"{percent.quantize(Decimal('0.001')):.3f}".rstrip("0").rstrip(".")
        label = f"{shown}% a year" + (" (what you typed)" if percent == plan.depreciation_percent else "")
        rows.append(_what_if(label, replace(plan, depreciation_percent=percent)))
    return tuple(rows)


def mileage_what_ifs(plan: LeaseInput) -> tuple[WhatIf, ...]:
    choices = [
        (plan.miles_allowed, "At the mile allowance"),
        (plan.miles_expected, "Miles you typed"),
        (min(100000, plan.miles_expected + 3000), "3,000 miles a year over what you typed"),
    ]
    rows = []
    seen = set()
    for miles, label in choices:
        if miles in seen:
            continue
        seen.add(miles)
        rows.append(_what_if(label, replace(plan, miles_expected=miles)))
    return tuple(rows)


def make_sample(state: str = "TX") -> LeaseInput:
    """A $33,000 selling price on a $35,000 MSRP, 36 months, 55% residual, 6% lease APR.

    The loan side is 6.9% for 60 months with $3,000 down. Tax is a sample 6% the visitor can change.
    """
    return LeaseInput(
        nickname="Sample sedan",
        msrp=Decimal("35000.00"),
        selling_price=Decimal("33000.00"),
        lease_months=36,
        lease_apr=Decimal("6.000"),
        residual_percent=Decimal("55.000"),
        cap_reduction=Decimal("2000.00"),
        acquisition_fee=Decimal("695.00"),
        disposition_fee=Decimal("395.00"),
        miles_allowed=12000,
        miles_expected=12000,
        overage_cents=Decimal("20.00"),
        buy_apr=Decimal("6.900"),
        buy_months=60,
        buy_down=Decimal("3000.00"),
        buy_fees=Decimal("500.00"),
        tax_percent=Decimal("6.000"),
        depreciation_percent=Decimal("15.000"),
        opportunity_percent=Decimal("4.000"),
        selling_cost=Decimal("0.00"),
        start_year=2027,
        start_month=1,
        state=normalize_state(state) or "TX",
    )


def plan_to_dict(plan: LeaseInput) -> dict:
    return {
        "nickname": plan.nickname,
        "msrp": str(plan.msrp),
        "selling_price": str(plan.selling_price),
        "lease_months": plan.lease_months,
        "lease_apr": str(plan.lease_apr),
        "residual_percent": str(plan.residual_percent),
        "cap_reduction": str(plan.cap_reduction),
        "acquisition_fee": str(plan.acquisition_fee),
        "disposition_fee": str(plan.disposition_fee),
        "miles_allowed": plan.miles_allowed,
        "miles_expected": plan.miles_expected,
        "overage_cents": str(plan.overage_cents),
        "buy_apr": str(plan.buy_apr),
        "buy_months": plan.buy_months,
        "buy_down": str(plan.buy_down),
        "buy_fees": str(plan.buy_fees),
        "tax_percent": str(plan.tax_percent),
        "depreciation_percent": str(plan.depreciation_percent),
        "opportunity_percent": str(plan.opportunity_percent),
        "selling_cost": str(plan.selling_cost),
        "start_year": plan.start_year,
        "start_month": plan.start_month,
        "state": plan.state,
    }


def plan_from_dict(payload: dict) -> LeaseInput:
    raw = dict(payload)
    return LeaseInput(
        nickname=str(raw.get("nickname") or "This car")[:40],
        msrp=money(raw["msrp"]),
        selling_price=money(raw["selling_price"]),
        lease_months=int(raw["lease_months"]),
        lease_apr=_apr(raw["lease_apr"]),
        residual_percent=_apr(raw["residual_percent"]),
        cap_reduction=money(raw["cap_reduction"]),
        acquisition_fee=money(raw["acquisition_fee"]),
        disposition_fee=money(raw["disposition_fee"]),
        miles_allowed=int(raw["miles_allowed"]),
        miles_expected=int(raw["miles_expected"]),
        overage_cents=money(raw["overage_cents"]),
        buy_apr=_apr(raw["buy_apr"]),
        buy_months=int(raw["buy_months"]),
        buy_down=money(raw["buy_down"]),
        buy_fees=money(raw["buy_fees"]),
        tax_percent=_apr(raw["tax_percent"]),
        depreciation_percent=_apr(raw["depreciation_percent"]),
        opportunity_percent=_apr(raw["opportunity_percent"]),
        selling_cost=money(raw["selling_cost"]),
        start_year=int(raw["start_year"]),
        start_month=int(raw["start_month"]),
        state=normalize_state(str(raw.get("state") or "")) or "TX",
    )
