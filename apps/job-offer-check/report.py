"""Downloadable PDF for the paid offer report. Core fonts only, so text is Latin-1 safe."""

from __future__ import annotations

from decimal import Decimal

from fpdf import FPDF

from copy_text import QUESTIONS, RESULTS_DISCLAIMER
from engine import OfferResult, gap_sentence

_REPLACE = {"—": "-", "–": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}


def _safe(text: str) -> str:
    for key, value in _REPLACE.items():
        text = text.replace(key, value)
    return text.encode("latin-1", "replace").decode("latin-1")


def _money(value) -> str:
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def build_report_pdf(result: OfferResult) -> bytes:
    plan = result.plan
    role_a = result.role_a
    role_b = result.role_b
    assert plan is not None and role_a is not None and role_b is not None
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text, size=10, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(width, size * 0.5 + 1, _safe(text))
        pdf.ln(1)

    para("Job Offer Check - full report", 16, "B")
    para("Educational worksheet. Not tax, legal, employment, or financial advice. Not a recommendation to accept an offer.", 9, "I")
    para(gap_sentence(result), 12, "B")
    para(
        f"Year 1 counted pay: {role_a.nickname} {_money(role_a.year_one.counted)}, "
        f"{role_b.nickname} {_money(role_b.year_one.counted)}. "
        f"Gap in year 1: {_money(result.gap_year_one)} ({role_b.nickname} minus {role_a.nickname}).",
        10,
    )
    para(
        f"Hourly, salary plus bonus only: {role_a.nickname} {_money(role_a.hourly)}, "
        f"{role_b.nickname} {_money(role_b.hourly)}.",
        10,
    )
    for role in (role_a, role_b):
        kept = "counted in year 1" if role.signing_kept else "not counted"
        para(f"{role.nickname}: signing bonus {kept}.", 10)
        para(role.nickname, 13, "B")
        for row in role.years:
            para(
                f"Year {row.year}: salary {_money(row.salary)}, bonus {_money(row.bonus)}, "
                f"match {_money(row.match)}, other {_money(row.other_cash)}, signing {_money(row.signing)}, "
                f"health {_money(row.health)}, commute {_money(row.commute)}, "
                f"paycheck dollars {_money(row.paycheck)}, counted pay {_money(row.counted)}.",
                8,
            )
    para("If one assumption changes", 13, "B")
    for row in result.what_ifs:
        para(
            f"{row.label} ({row.years} years): {role_a.nickname} {_money(row.a_total)}, "
            f"{role_b.nickname} {_money(row.b_total)}, gap {_money(row.gap)}.",
            9,
        )
    para("The CSV from the app has the same rows. Income tax is not in any of them.", 8, "I")
    para("Questions to check before you rely on this", 13, "B")
    for question in QUESTIONS:
        para(f"- {question}", 9)
    para(RESULTS_DISCLAIMER, 8, "I")
    return bytes(pdf.output())
