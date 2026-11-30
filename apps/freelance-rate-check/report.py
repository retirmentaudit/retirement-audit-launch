"""Downloadable PDF for the paid rate report. Core fonts only, so text is Latin-1 safe."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF

from copy_text import QUESTIONS, RESULTS_DISCLAIMER
from engine import FIGURES_YEAR, RateResult, rate_sentence

_REPLACE = {"—": "-", "–": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}


def _safe(text: str) -> str:
    for key, value in _REPLACE.items():
        text = text.replace(key, value)
    return text.encode("latin-1", "replace").decode("latin-1")


def _money(value) -> str:
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def build_report_pdf(result: RateResult) -> bytes:
    plan = result.plan
    wage = result.wage
    solved = result.solved
    assert plan is not None and wage is not None and solved is not None
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text, size=10, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(width, size * 0.5 + 1, _safe(text))
        pdf.ln(1)

    para("Freelance Rate Check - full report", 16, "B")
    para(
        "Educational worksheet. Not tax, legal, or employment advice. Not a tax return. Not a recommendation to leave a job.",
        9,
        "I",
    )
    para(rate_sentence(result), 12, "B")
    para(
        f"Salary {_money(plan.salary)}. Set-aside {plan.tax_percent}%. "
        f"Wage base {_money(plan.wage_base)} ({FIGURES_YEAR} published figure unless you changed it). "
        f"Billable hours: {plan.hours_per_week} a week for {plan.weeks} weeks ({solved.hours} hours).",
        10,
    )
    para("Salary side", 13, "B")
    para(
        f"Social Security {_money(wage.social_security)}. Medicare {_money(wage.medicare)}. "
        f"Set-aside {_money(wage.income_set_aside)}. Health {_money(wage.health)}. "
        f"Other job costs {_money(wage.job_costs)}. Leftover {_money(wage.spendable)}.",
        10,
    )
    para("Freelance side at the solved rate", 13, "B")
    para(
        f"Rate {_money(solved.rate)} an hour. Billings {_money(solved.billings)}. "
        f"Expenses {_money(solved.expenses)}. Health {_money(solved.health)}. Profit {_money(solved.profit)}.",
        10,
    )
    para(
        f"Self-employment Social Security {_money(solved.social_security)}. Medicare {_money(solved.medicare)}. "
        f"Combined {_money(solved.se_tax)}. Half subtracted before the set-aside: {_money(solved.half_se)}. "
        f"Set-aside {_money(solved.income_set_aside)}. Leftover {_money(solved.spendable)}.",
        10,
    )
    para(
        f"Even split of self-employment tax plus the set-aside: {_money(result.monthly_set_aside)} a month, "
        f"{_money(result.quarterly_set_aside)} a quarter. Not an IRS voucher.",
        10,
    )
    if result.current is not None:
        gap = wage.spendable - result.current.spendable
        if gap > 0:
            current_line = (
                f"At the current rate of {_money(result.current.rate)}: billings {_money(result.current.billings)}, "
                f"leftover {_money(result.current.spendable)}, which is {_money(gap)} less than the salary leftover."
            )
        elif gap < 0:
            current_line = (
                f"At the current rate of {_money(result.current.rate)}: billings {_money(result.current.billings)}, "
                f"leftover {_money(result.current.spendable)}, which is {_money(-gap)} more than the salary leftover."
            )
        else:
            current_line = f"At the current rate of {_money(result.current.rate)}, the leftover matches the salary."
        para(current_line, 10)
    para("If the hours or the percent change", 13, "B")
    para(
        "A lower set-aside percent raises the salary leftover, so the matching rate can go up. The same percent is used on both sides.",
        9,
        "I",
    )
    for row in result.cases:
        para(
            f"{row.label}: {_money(row.rate)} an hour, billings {_money(row.billings)}, "
            f"{row.hours_per_week} hours a week for {row.weeks} weeks.",
            9,
        )
    para("Questions to check before you rely on this", 13, "B")
    for question in QUESTIONS:
        para(f"- {question}", 9)
    para(RESULTS_DISCLAIMER, 8, "I")
    return bytes(pdf.output())
