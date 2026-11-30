"""Rent-versus-buy arithmetic on assumptions the visitor types.

Nominal dollars. No tax deduction. No forecast. The mortgage payment is the
standard fully amortizing fixed payment. Wealth at each year-end is what is
left if the home is sold then, compared with investing the cash that was not
spent on the house at the return the visitor typed.
"""

from __future__ import annotations
from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP

from states import normalize_state

CENT = Decimal("0.01")
DOLLAR = Decimal("1")


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _pct(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class HousingInput:
    home_price: Decimal
    down_payment: Decimal
    annual_rate: Decimal
    term_years: int
    monthly_rent: Decimal
    horizon_years: int
    property_tax_annual: Decimal
    home_insurance_annual: Decimal
    maintenance_pct: Decimal
    hoa_monthly: Decimal
    closing_cost_pct: Decimal
    selling_cost_pct: Decimal
    appreciation_pct: Decimal
    rent_growth_pct: Decimal
    renter_insurance_annual: Decimal
    investment_return_pct: Decimal
    pmi_monthly: Decimal
    state: str


@dataclass(frozen=True)
class YearSnapshot:
    year: int
    rent_paid: Decimal
    owner_cash: Decimal
    home_value: Decimal
    mortgage_balance: Decimal
    owner_wealth: Decimal
    renter_wealth: Decimal
    wealth_gap: Decimal
    pmi_paid: Decimal


@dataclass(frozen=True)
class MonthOne:
    principal_and_interest: Decimal
    property_tax: Decimal
    insurance: Decimal
    maintenance: Decimal
    hoa: Decimal
    pmi: Decimal
    owner_total: Decimal
    rent: Decimal
    renter_insurance: Decimal
    renter_total: Decimal


@dataclass(frozen=True)
class HousingResult:
    ok: bool
    errors: tuple[str, ...]
    plan: HousingInput | None
    loan_amount: Decimal
    monthly_payment: Decimal
    upfront_cash: Decimal
    closing_costs: Decimal
    pmi_months: int
    month_one: MonthOne | None
    years: tuple[YearSnapshot, ...]
    owner_wealth: Decimal
    renter_wealth: Decimal
    wealth_gap: Decimal
    break_even_year: int | None


def monthly_payment(principal: Decimal, annual_rate_pct: Decimal, months: int) -> Decimal:
    """Fixed payment that amortizes `principal` over `months` at a monthly rate of APR/12."""
    principal = money(principal)
    if principal <= 0 or months <= 0:
        return Decimal("0.00")
    if annual_rate_pct <= 0:
        return money(principal / Decimal(months))
    rate = (annual_rate_pct / Decimal(100)) / Decimal(12)
    factor = (1 + rate) ** months
    return money(principal * rate * factor / (factor - 1))


def _grow(amount: Decimal, annual_pct: Decimal, years: int) -> Decimal:
    if years <= 0:
        return money(amount)
    factor = (1 + annual_pct / Decimal(100)) ** years
    return money(amount * factor)


def _monthly_return(annual_pct: Decimal) -> Decimal:
    if annual_pct <= 0:
        return Decimal(0)
    annual = 1 + annual_pct / Decimal(100)
    return annual ** (Decimal(1) / Decimal(12)) - 1


def _step_mortgage(balance: Decimal, payment: Decimal, monthly_rate: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Return interest, principal, new balance. Payment shrinks on the last month."""
    if balance <= 0:
        return Decimal("0.00"), Decimal("0.00"), Decimal("0.00")
    interest = money(balance * monthly_rate) if monthly_rate > 0 else Decimal("0.00")
    due = money(balance + interest)
    paid = payment if payment < due else due
    principal = money(paid - interest)
    if principal < 0:
        principal = Decimal("0.00")
        new_balance = money(balance + interest - paid)
    else:
        new_balance = money(balance - principal)
    return interest, principal, new_balance


def compare(plan: HousingInput) -> HousingResult:
    loan = money(plan.home_price - plan.down_payment)
    months = plan.term_years * 12
    payment = monthly_payment(loan, plan.annual_rate, months)
    closing = money(plan.home_price * plan.closing_cost_pct / Decimal(100))
    upfront = money(plan.down_payment + closing)
    monthly_rate = (plan.annual_rate / Decimal(100)) / Decimal(12) if plan.annual_rate > 0 else Decimal(0)
    invest_rate = _monthly_return(plan.investment_return_pct)
    pmi_cutoff = money(plan.home_price * Decimal("0.80"))

    balance = loan
    renter_account = upfront
    owner_account = Decimal("0.00")
    pmi_months = 0
    years: list[YearSnapshot] = []
    month_one: MonthOne | None = None

    for year in range(1, plan.horizon_years + 1):
        value_start = _grow(plan.home_price, plan.appreciation_pct, year - 1)
        value_end = _grow(plan.home_price, plan.appreciation_pct, year)
        tax_year = _grow(plan.property_tax_annual, plan.appreciation_pct, year - 1)
        ins_year = _grow(plan.home_insurance_annual, plan.appreciation_pct, year - 1)
        maint_year = money(value_start * plan.maintenance_pct / Decimal(100))
        rent_month = _grow(plan.monthly_rent, plan.rent_growth_pct, year - 1)
        tax_month = money(tax_year / Decimal(12))
        ins_month = money(ins_year / Decimal(12))
        maint_month = money(maint_year / Decimal(12))
        renter_ins_month = money(plan.renter_insurance_annual / Decimal(12))
        year_owner = Decimal("0.00")
        year_rent = Decimal("0.00")
        year_pmi = Decimal("0.00")

        for _month in range(12):
            renter_account = money(renter_account * (1 + invest_rate))
            owner_account = money(owner_account * (1 + invest_rate))
            charge_pmi = balance > pmi_cutoff and plan.pmi_monthly > 0
            pmi = plan.pmi_monthly if charge_pmi else Decimal("0.00")
            if charge_pmi:
                pmi_months += 1
                year_pmi += pmi
            interest, _principal, balance = _step_mortgage(balance, payment, monthly_rate)
            pi = money(interest + _principal)
            owner_cash = money(pi + tax_month + ins_month + maint_month + plan.hoa_monthly + pmi)
            renter_cash = money(rent_month + renter_ins_month)
            gap = money(owner_cash - renter_cash)
            if gap > 0:
                renter_account = money(renter_account + gap)
            elif gap < 0:
                owner_account = money(owner_account + (-gap))
            year_owner += owner_cash
            year_rent += renter_cash
            if month_one is None:
                month_one = MonthOne(
                    principal_and_interest=pi,
                    property_tax=tax_month,
                    insurance=ins_month,
                    maintenance=maint_month,
                    hoa=plan.hoa_monthly,
                    pmi=pmi,
                    owner_total=owner_cash,
                    rent=rent_month,
                    renter_insurance=renter_ins_month,
                    renter_total=renter_cash,
                )

        selling = money(value_end * plan.selling_cost_pct / Decimal(100))
        proceeds = money(value_end - selling - balance)
        owner_wealth = money(proceeds + owner_account)
        renter_wealth = renter_account
        years.append(
            YearSnapshot(
                year=year,
                rent_paid=money(year_rent),
                owner_cash=money(year_owner),
                home_value=value_end,
                mortgage_balance=balance,
                owner_wealth=owner_wealth,
                renter_wealth=renter_wealth,
                wealth_gap=money(owner_wealth - renter_wealth),
                pmi_paid=money(year_pmi),
            )
        )

    final = years[-1]
    break_even = next((snap.year for snap in years if snap.wealth_gap >= 0), None)
    return HousingResult(
        ok=True,
        errors=(),
        plan=plan,
        loan_amount=loan,
        monthly_payment=payment,
        upfront_cash=upfront,
        closing_costs=closing,
        pmi_months=pmi_months,
        month_one=month_one,
        years=tuple(years),
        owner_wealth=final.owner_wealth,
        renter_wealth=final.renter_wealth,
        wealth_gap=final.wealth_gap,
        break_even_year=break_even,
    )


def _bad(errors: list[str]) -> HousingResult:
    return HousingResult(False, tuple(errors), None, Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), 0, None, (), Decimal("0"), Decimal("0"), Decimal("0"), None)


def _in_range(value: Decimal, low: Decimal, high: Decimal) -> bool:
    return low <= value <= high


def build_comparison(raw: dict) -> HousingResult:
    errors: list[str] = []
    code = normalize_state(raw.get("state"))
    if not code:
        errors.append("Choose a US state of residence. The math does not apply state tax rules.")

    def grab(key, low, high, label, kind="money"):
        try:
            value = money(raw.get(key) if raw.get(key) is not None else 0)
        except Exception:
            errors.append(f"{label} is not a number.")
            return Decimal("0")
        if not _in_range(value, low, high):
            if kind == "money":
                errors.append(f"{label} must be between ${low:,.0f} and ${high:,.0f}.")
            else:
                errors.append(f"{label} must be between {low:g} and {high:g}.")
        return value

    price = grab("home_price", Decimal("10000"), Decimal("20000000"), "Home price")
    down = grab("down_payment", Decimal("0"), Decimal("20000000"), "Down payment")
    if down > price:
        errors.append("Down payment cannot be more than the home price.")
    rate = grab("annual_rate", Decimal("0"), Decimal("20"), "Mortgage rate", "pct")
    rent = grab("monthly_rent", Decimal("1"), Decimal("100000"), "Monthly rent")
    tax = grab("property_tax_annual", Decimal("0"), Decimal("500000"), "Property tax")
    insurance = grab("home_insurance_annual", Decimal("0"), Decimal("100000"), "Home insurance")
    maint = grab("maintenance_pct", Decimal("0"), Decimal("10"), "Maintenance percent", "pct")
    hoa = grab("hoa_monthly", Decimal("0"), Decimal("10000"), "HOA")
    closing_pct = grab("closing_cost_pct", Decimal("0"), Decimal("10"), "Closing-cost percent", "pct")
    selling_pct = grab("selling_cost_pct", Decimal("0"), Decimal("15"), "Selling-cost percent", "pct")
    appr = grab("appreciation_pct", Decimal("-10"), Decimal("20"), "Home appreciation", "pct")
    rent_growth = grab("rent_growth_pct", Decimal("-10"), Decimal("20"), "Rent growth", "pct")
    renter_ins = grab("renter_insurance_annual", Decimal("0"), Decimal("20000"), "Renter insurance")
    invest = grab("investment_return_pct", Decimal("0"), Decimal("15"), "Assumed return", "pct")
    pmi = grab("pmi_monthly", Decimal("0"), Decimal("5000"), "Monthly PMI")

    try:
        term = int(raw.get("term_years"))
    except (TypeError, ValueError):
        term = 0
    if term not in range(1, 41):
        errors.append("Loan term must be between 1 and 40 years.")
    try:
        horizon = int(raw.get("horizon_years"))
    except (TypeError, ValueError):
        horizon = 0
    if horizon not in range(1, 41):
        errors.append("Years to compare must be between 1 and 40.")
    if errors:
        return _bad(errors)

    plan = HousingInput(
        home_price=price,
        down_payment=down,
        annual_rate=rate,
        term_years=term,
        monthly_rent=rent,
        horizon_years=horizon,
        property_tax_annual=tax,
        home_insurance_annual=insurance,
        maintenance_pct=maint,
        hoa_monthly=hoa,
        closing_cost_pct=closing_pct,
        selling_cost_pct=selling_pct,
        appreciation_pct=appr,
        rent_growth_pct=rent_growth,
        renter_insurance_annual=renter_ins,
        investment_return_pct=invest,
        pmi_monthly=pmi,
        state=code or "",
    )
    return compare(plan)


def sensitivity(plan: HousingInput) -> dict:
    """Three small tables. Each cell reruns the same worksheet with one input changed."""
    horizons = []
    for years in (3, 5, 7, 10, plan.horizon_years):
        if any(row["years"] == years for row in horizons):
            continue
        if not 1 <= years <= 40:
            continue
        result = compare(replace(plan, horizon_years=years))
        horizons.append(
            {
                "years": years,
                "gap": result.wealth_gap,
                "break_even": result.break_even_year,
                "owner": result.owner_wealth,
                "renter": result.renter_wealth,
            }
        )
    horizons.sort(key=lambda row: row["years"])

    def rate_rows(field: str, bumps: tuple[Decimal, ...]) -> list[dict]:
        current = getattr(plan, field)
        rows = []
        seen = set()
        for value in bumps:
            value = _pct(value)
            if value in seen:
                continue
            if value < Decimal("-10") or value > Decimal("20"):
                continue
            seen.add(value)
            result = compare(replace(plan, **{field: value}))
            rows.append({"rate": value, "gap": result.wealth_gap, "break_even": result.break_even_year, "yours": value == current})
        return rows

    return {
        "horizons": horizons,
        "appreciation": rate_rows("appreciation_pct", (Decimal("0"), plan.appreciation_pct, plan.appreciation_pct + Decimal("2"))),
        "rent_growth": rate_rows("rent_growth_pct", (Decimal("0"), plan.rent_growth_pct, plan.rent_growth_pct + Decimal("2"))),
    }


def housing_to_dict(plan: HousingInput) -> dict:
    return {
        "home_price": str(plan.home_price),
        "down_payment": str(plan.down_payment),
        "annual_rate": str(plan.annual_rate),
        "term_years": plan.term_years,
        "monthly_rent": str(plan.monthly_rent),
        "horizon_years": plan.horizon_years,
        "property_tax_annual": str(plan.property_tax_annual),
        "home_insurance_annual": str(plan.home_insurance_annual),
        "maintenance_pct": str(plan.maintenance_pct),
        "hoa_monthly": str(plan.hoa_monthly),
        "closing_cost_pct": str(plan.closing_cost_pct),
        "selling_cost_pct": str(plan.selling_cost_pct),
        "appreciation_pct": str(plan.appreciation_pct),
        "rent_growth_pct": str(plan.rent_growth_pct),
        "renter_insurance_annual": str(plan.renter_insurance_annual),
        "investment_return_pct": str(plan.investment_return_pct),
        "pmi_monthly": str(plan.pmi_monthly),
        "state": plan.state,
    }


def housing_from_dict(payload: dict) -> HousingInput:
    def dec(key):
        return money(payload[key])

    return HousingInput(
        home_price=dec("home_price"),
        down_payment=dec("down_payment"),
        annual_rate=dec("annual_rate"),
        term_years=int(payload["term_years"]),
        monthly_rent=dec("monthly_rent"),
        horizon_years=int(payload["horizon_years"]),
        property_tax_annual=dec("property_tax_annual"),
        home_insurance_annual=dec("home_insurance_annual"),
        maintenance_pct=dec("maintenance_pct"),
        hoa_monthly=dec("hoa_monthly"),
        closing_cost_pct=dec("closing_cost_pct"),
        selling_cost_pct=dec("selling_cost_pct"),
        appreciation_pct=dec("appreciation_pct"),
        rent_growth_pct=dec("rent_growth_pct"),
        renter_insurance_annual=dec("renter_insurance_annual"),
        investment_return_pct=dec("investment_return_pct"),
        pmi_monthly=dec("pmi_monthly"),
        state=str(payload.get("state") or ""),
    )


def make_sample(state: str = "TX") -> HousingInput:
    """A $400,000 example. Every rate is a placeholder the visitor can change."""
    return HousingInput(
        home_price=Decimal("400000.00"),
        down_payment=Decimal("80000.00"),
        annual_rate=Decimal("6.50"),
        term_years=30,
        monthly_rent=Decimal("2200.00"),
        horizon_years=7,
        property_tax_annual=Decimal("4400.00"),
        home_insurance_annual=Decimal("1800.00"),
        maintenance_pct=Decimal("1.00"),
        hoa_monthly=Decimal("0.00"),
        closing_cost_pct=Decimal("2.00"),
        selling_cost_pct=Decimal("6.00"),
        appreciation_pct=Decimal("3.00"),
        rent_growth_pct=Decimal("3.00"),
        renter_insurance_annual=Decimal("180.00"),
        investment_return_pct=Decimal("5.00"),
        pmi_monthly=Decimal("0.00"),
        state=normalize_state(state) or "TX",
    )


def sample_form(state: str = "TX") -> dict:
    plan = make_sample(state)
    raw = housing_to_dict(plan)
    raw["state"] = plan.state
    return raw
