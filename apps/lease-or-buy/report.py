"""Downloadable PDF for the paid lease-or-buy report. Core fonts only, so text is Latin-1 safe."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF

from copy_text import QUESTIONS, RESULTS_DISCLAIMER
from engine import LeaseResult, depreciation_what_ifs, duration_label, mileage_what_ifs, month_label

_REPLACE = {"—": "-", "–": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}


def _safe(text: str) -> str:
    for key, value in _REPLACE.items():
        text = text.replace(key, value)
    return text.encode("latin-1", "replace").decode("latin-1")


def _money(value) -> str:
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def build_report_pdf(result: LeaseResult) -> bytes:
    plan = result.plan
    lease = result.lease
    buy = result.buy
    assert plan is not None and lease is not None and buy is not None
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text, size=10, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(width, size * 0.5 + 1, _safe(text))
        pdf.ln(1)

    para("Lease or Buy Check - full breakdown", 16, "B")
    para("Educational worksheet. Not auto-finance, tax, or legal advice. Not a recommendation to lease or buy.", 9, "I")
    para(
        f"{plan.nickname}: MSRP {_money(plan.msrp)}, selling price {_money(plan.selling_price)}, "
        f"compared over {duration_label(plan.lease_months)}.",
        10,
    )
    who = {"lease": "Leasing costs less", "buy": "Buying costs less", "tie": "The two paths cost the same"}[result.lower or "tie"]
    para(f"{who} by {_money(result.gap)} over that term. Lease payment {_money(lease.payment)}. Loan payment {_money(buy.scheduled_payment)}.", 11, "B")
    para("How the lease payment is built", 13, "B")
    para(
        f"Money factor {lease.money_factor} (APR {plan.lease_apr}% divided by 2,400). "
        f"Residual {_money(lease.residual)}. Amount financed {_money(lease.adjusted_cap)}. "
        f"Depreciation {_money(lease.depreciation)}. Rent charge {_money(lease.rent_charge)}. "
        f"Tax {_money(lease.monthly_tax)}. Payment {_money(lease.payment)}.",
        10,
    )
    para(
        f"Due at signing {_money(lease.due_at_signing)}. Mileage charge {_money(lease.overage)}. "
        f"Disposition and mileage together {_money(lease.end_charges)}. All lease cash {_money(lease.total_cash)}.",
        10,
    )
    para("The loan over the same months", 13, "B")
    para(
        f"Tax {_money(buy.sales_tax)} on the selling price. Amount financed {_money(buy.amount_financed)}. "
        f"Payment {_money(buy.scheduled_payment)}. Payments during the comparison {_money(buy.payments_in_window)}. "
        f"Balance still owed {_money(buy.remaining_balance)}. Resale assumption {_money(buy.resale)}. "
        f"Equity {_money(buy.equity)}.",
        10,
    )
    para(
        f"If the loan is kept to its own end, interest is {_money(buy.total_interest)} over {duration_label(buy.months)}. "
        "That is not the comparison above.",
        10,
    )
    para(
        f"Cash one path ties up at the start earns an assumed {_money(result.opportunity_cost)} "
        f"at {plan.opportunity_percent}% on the {result.opportunity_on} path. Net lease cost {_money(result.lease_net)}. "
        f"Net buy cost {_money(result.buy_net)}.",
        10,
    )
    para("If depreciation were different", 13, "B")
    for row in depreciation_what_ifs(plan):
        para(f"{row.label}: {row.lower} by {_money(row.gap)}. Lease {_money(row.lease_net)}, buy {_money(row.buy_net)}.", 9)
    para("If the miles were different", 13, "B")
    for row in mileage_what_ifs(plan):
        para(f"{row.label}: {row.lower} by {_money(row.gap)}. Lease {_money(row.lease_net)}, buy {_money(row.buy_net)}.", 9)
    para(f"Loan payments from {month_label(plan.start_year, plan.start_month)}, first 12 months", 13, "B")
    for row in buy.rows[:12]:
        para(
            f"{month_label(row.year, row.month)}: pay {_money(row.payment)}, interest {_money(row.interest)}, "
            f"balance {_money(row.balance)}.",
            8,
        )
    para("The CSV from the app has every month of the comparison. This PDF lists the first year of the loan.", 8, "I")
    para("Questions to check before you rely on this", 13, "B")
    for question in QUESTIONS:
        para(f"- {question}", 9)
    para(RESULTS_DISCLAIMER, 8, "I")
    return bytes(pdf.output())
