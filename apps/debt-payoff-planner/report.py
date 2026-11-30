"""Downloadable PDF for the paid schedule. Core fonts only, so text is Latin-1 safe."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF

from copy_text import QUESTIONS, RESULTS_DISCLAIMER
from engine import METHOD_LABELS, Comparison, duration_label, extra_scenarios, interest_saved, month_label

_REPLACE = {"—": "-", "–": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}


def _safe(text: str) -> str:
    for key, value in _REPLACE.items():
        text = text.replace(key, value)
    return text.encode("latin-1", "replace").decode("latin-1")


def _money(value) -> str:
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def build_report_pdf(comparison: Comparison) -> bytes:
    plan = comparison.plan
    focus = comparison.focus_result()
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text, size=10, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(width, size * 0.5 + 1, _safe(text))
        pdf.ln(1)

    para("Debt Payoff Planner - full schedule", 16, "B")
    para(
        "Educational worksheet. Not financial, credit, or legal advice. Not a credit-repair or debt-settlement service.",
        9,
        "I",
    )
    names = ", ".join(f"{debt.name} {_money(debt.balance)} at {debt.apr}% (minimum {_money(debt.minimum)})" for debt in plan.debts)
    para(f"Balances: {names}", 10)
    para(f"Extra monthly amount on the rollover paths: {_money(plan.extra_payment)}.", 10)
    para(f"First payment month: {month_label(plan.start_year, plan.start_month)}.", 10)
    if focus is None:
        para("Neither rollover path clears these balances under the payments you typed.", 11, "B")
    else:
        saved = interest_saved(comparison, focus.method)
        para(
            f"Lower-interest rollover path on these numbers: {METHOD_LABELS[focus.method]}. "
            f"{duration_label(focus.months)}. Interest {_money(focus.total_interest)}."
            + (f" That is {_money(saved)} less interest than minimum only." if saved is not None else ""),
            11,
            "B",
        )
    para("The three paths", 13, "B")
    for method in ("avalanche", "snowball", "minimum"):
        result = comparison.methods[method]
        if result.pays_off:
            para(
                f"{METHOD_LABELS[method]}: {duration_label(result.months)}, "
                f"interest {_money(result.total_interest)}, paid through {month_label(result.payoff_year, result.payoff_month)}. "
                f"Order: {', '.join(result.payoff_order)}.",
                10,
            )
        else:
            para(f"{METHOD_LABELS[method]}: does not clear the balances under these payments.", 10)
    if focus is not None:
        para(f"If the extra amount were higher ({METHOD_LABELS[focus.method]})", 13, "B")
        for row in extra_scenarios(plan, focus.method):
            if row["pays_off"]:
                para(
                    f"Extra {_money(row['extra'])}: {duration_label(row['months'])}, interest {_money(row['interest'])}, "
                    f"through {month_label(row['payoff_year'], row['payoff_month'])}.",
                    10,
                )
            else:
                para(f"Extra {_money(row['extra'])}: does not clear the balances.", 10)
        para(f"Month-by-month, {METHOD_LABELS[focus.method]}", 13, "B")
        shown = focus.schedule if len(focus.schedule) <= 180 else focus.schedule[:60]
        for row in shown:
            cleared = f" Cleared: {', '.join(row.cleared)}." if row.cleared else ""
            para(
                f"{month_label(row.year, row.month)}: pay {_money(row.payment)}, "
                f"interest {_money(row.interest)}, balance left {_money(row.balance)}.{cleared}",
                8,
            )
        if len(focus.schedule) > 180:
            para("The on-screen schedule has every remaining month. This PDF lists the first 60.", 8, "I")
    para("Questions to check before you rely on this", 13, "B")
    for question in QUESTIONS:
        para(f"- {question}", 9)
    para(RESULTS_DISCLAIMER, 8, "I")
    return bytes(pdf.output())
