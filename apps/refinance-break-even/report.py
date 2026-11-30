"""Downloadable PDF for the paid refinance report. Core fonts only, so text is Latin-1 safe."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF

from copy_text import QUESTIONS, RESULTS_DISCLAIMER
from engine import RefinanceResult, duration_label, month_label, rate_what_ifs, simple_break_even_text, term_what_ifs

_REPLACE = {"—": "-", "–": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}


def _safe(text: str) -> str:
    for key, value in _REPLACE.items():
        text = text.replace(key, value)
    return text.encode("latin-1", "replace").decode("latin-1")


def _money(value) -> str:
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def build_report_pdf(result: RefinanceResult) -> bytes:
    plan = result.plan
    keep = result.keep
    refi = result.refi
    assert plan is not None and keep is not None and refi is not None and result.horizon is not None
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text, size=10, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(width, size * 0.5 + 1, _safe(text))
        pdf.ln(1)

    para("Refinance Break-Even - full report", 16, "B")
    para("Educational worksheet. Not mortgage, tax, or legal advice. Not a recommendation to refinance.", 9, "I")
    para(
        f"Payoff balance {_money(plan.balance)} at {plan.current_apr}% with {plan.remaining_months} payments left. "
        f"New loan {plan.new_apr}% for {plan.new_months} months. Closing costs {_money(plan.closing_costs)}, "
        f"of which {_money(plan.cash_at_closing)} is paid in cash and {_money(plan.rolled_costs)} is added to the balance.",
        10,
    )
    para(f"New balance {_money(plan.new_principal)}. First payment {month_label(plan.start_year, plan.start_month)}.", 10)
    para(
        f"Current payment {_money(keep.scheduled_payment)}. New payment {_money(refi.scheduled_payment)}. "
        + simple_break_even_text(result),
        11,
        "B",
    )
    ahead = result.horizon.ahead
    direction = "ahead" if ahead > 0 else "behind" if ahead < 0 else "even"
    para(
        f"After {duration_label(result.horizon.month)}, refinancing is {direction} by {_money(abs(ahead))} "
        "on cash paid plus the balance still owed.",
        11,
        "B",
    )
    if result.true_breakeven_month:
        para(f"Refinancing pulls ahead in {duration_label(result.true_breakeven_month)}.", 10)
    else:
        para("Refinancing does not pull ahead before both loans would be paid off.", 10)
    para(
        f"Interest if each loan is kept to its own end: current {_money(keep.total_interest)} "
        f"over {duration_label(keep.months)}, new {_money(refi.total_interest)} over {duration_label(refi.months)}.",
        10,
    )
    para("If the quoted rate were different", 13, "B")
    for row in rate_what_ifs(plan):
        when = duration_label(row.true_breakeven_month) if row.true_breakeven_month else "does not pull ahead"
        para(
            f"{row.label} ({row.apr}%): payment {_money(row.payment)}, pulls ahead in {when}, "
            f"horizon {_money(row.horizon_ahead)}.",
            9,
        )
    para("If the new term were 15 or 30 years", 13, "B")
    for row in term_what_ifs(plan):
        when = duration_label(row.true_breakeven_month) if row.true_breakeven_month else "does not pull ahead"
        para(f"{row.label}: payment {_money(row.payment)}, pulls ahead in {when}, horizon {_money(row.horizon_ahead)}.", 9)
    para("Once a year", 13, "B")
    limit = max(keep.months, refi.months)
    for month in range(12, limit + 1, 12):
        keep_row = next((row for row in keep.rows if row.index == month), None)
        refi_row = next((row for row in refi.rows if row.index == month), None)
        keep_bal = _money(keep_row.balance) if keep_row else "$0.00"
        refi_bal = _money(refi_row.balance) if refi_row else "$0.00"
        para(f"Month {month}: current balance {keep_bal}, new balance {refi_bal}.", 8)
    para("The CSV from the app has every month. This PDF keeps one row a year.", 8, "I")
    para("Questions to check before you rely on this", 13, "B")
    for question in QUESTIONS:
        para(f"- {question}", 9)
    para(RESULTS_DISCLAIMER, 8, "I")
    return bytes(pdf.output())
