"""Downloadable PDF for the paid comparison. Core fonts only, so text is Latin-1 safe."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF

from copy_text import QUESTIONS, RESULTS_DISCLAIMER
from engine import HousingResult, sensitivity

_REPLACE = {"—": "-", "–": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}


def _safe(text: str) -> str:
    for key, value in _REPLACE.items():
        text = text.replace(key, value)
    return text.encode("latin-1", "replace").decode("latin-1")


def _money(value) -> str:
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _gap_phrase(gap: Decimal) -> str:
    if gap > 0:
        return f"owning ahead by {_money(gap)}"
    if gap < 0:
        return f"renting ahead by {_money(abs(gap))}"
    return "the two paths finish even"


def build_report_pdf(result: HousingResult) -> bytes:
    plan = result.plan
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text, size=10, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(width, size * 0.5 + 1, _safe(text))
        pdf.ln(1)

    para("Rent or Buy Check - full comparison", 16, "B")
    para(
        "Educational worksheet. Not real estate, mortgage, tax, or investment advice. Not a recommendation to rent or buy.",
        9,
        "I",
    )
    para(
        f"Price {_money(plan.home_price)}, down payment {_money(plan.down_payment)}, "
        f"rate {plan.annual_rate}% , term {plan.term_years} years, rent {_money(plan.monthly_rent)} / month, "
        f"horizon {plan.horizon_years} years.",
        10,
    )
    para(
        f"Loan {_money(result.loan_amount)}. Fixed payment {_money(result.monthly_payment)} / month. "
        f"Cash at the start (down payment + closing costs) {_money(result.upfront_cash)}.",
        10,
    )
    para(f"After {plan.horizon_years} years, {_gap_phrase(result.wealth_gap)} under these assumptions.", 12, "B")
    if result.break_even_year:
        para(f"Owning is ahead from year {result.break_even_year} if the home is sold that year.", 10)
    else:
        para(f"Owning is still behind after {plan.horizon_years} years if the home is sold then.", 10)
    month = result.month_one
    para("First month of housing cash", 13, "B")
    para(
        f"Owning {_money(month.owner_total)}: principal and interest {_money(month.principal_and_interest)}, "
        f"tax {_money(month.property_tax)}, insurance {_money(month.insurance)}, "
        f"maintenance {_money(month.maintenance)}, HOA {_money(month.hoa)}, PMI {_money(month.pmi)}.",
        10,
    )
    para(f"Renting {_money(month.renter_total)}: rent {_money(month.rent)}, renter insurance {_money(month.renter_insurance)}.", 10)
    if result.pmi_months:
        para(
            f"PMI you typed is charged for {result.pmi_months} months in this worksheet, "
            "then the estimated balance is at or below 80 percent of the purchase price. "
            "FHA and other loans can differ.",
            9,
        )
    para("Year by year, if sold at the end of that year", 13, "B")
    for year in result.years:
        para(
            f"Year {year.year}: owner wealth {_money(year.owner_wealth)}, renter wealth {_money(year.renter_wealth)}, "
            f"{_gap_phrase(year.wealth_gap)}. Home value {_money(year.home_value)}, "
            f"balance {_money(year.mortgage_balance)}.",
            8,
        )
    tables = sensitivity(plan)
    para("What if you stay a different number of years", 13, "B")
    for row in tables["horizons"]:
        be = f"ahead from year {row['break_even']}" if row["break_even"] else "owning still behind"
        para(f"{row['years']} years: {_gap_phrase(row['gap'])} ({be}).", 10)
    para("What if appreciation is different", 13, "B")
    for row in tables["appreciation"]:
        para(f"{row['rate']}% a year: {_gap_phrase(row['gap'])}.", 10)
    para("What if rent growth is different", 13, "B")
    for row in tables["rent_growth"]:
        para(f"{row['rate']}% a year: {_gap_phrase(row['gap'])}.", 10)
    para("Questions to check before you rely on this", 13, "B")
    for question in QUESTIONS:
        para(f"- {question}", 9)
    para(RESULTS_DISCLAIMER, 8, "I")
    return bytes(pdf.output())
