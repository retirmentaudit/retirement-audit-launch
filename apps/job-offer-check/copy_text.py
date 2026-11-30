"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Job Offer Check"
QUIET_LINE = "Educational information only, not tax, legal, or employment advice."
TAGLINE = "Add the salary, bonus, match, health premium, and commute you type, and see which offer counts more."
ALT_TAGLINE = "A free preview of the first year and the full stay. The year-by-year report is a one-time payment."

BULLETS = (
    "Type two offers. A nickname is enough. No employer login, no Social Security number, and no home address.",
    "The free preview shows counted pay for the first year, an hourly figure for salary plus bonus, and the gap over the years you plan to stay.",
    "Counted pay adds salary, bonus, match, other employer cash, and a signing bonus you would keep, then subtracts the health premium and commute you pay.",
    f"The year-by-year rows, the what-ifs, and a PDF are a one-time ${PRICE_DOLLARS}. No subscription.",
)

LANDING_STRIP = (
    "Educational information only. Not tax, legal, employment, or financial advice, and not a recommendation to accept either offer. "
    "We are not a recruiter, employer, or benefits advisor, and we are not affiliated with any employer. "
    "Income tax is not estimated. A retirement match is counted as employer cash in that year, not as an investment return."
)

SHORT_DISCLAIMER = (
    "Educational information only — not tax, legal, employment, or financial advice. Job Offer Check is independent "
    "software. It is not a recruiter, an employer, or a recommendation to accept an offer. "
    "We don't guarantee any salary, bonus, match, or commute cost."
)

RESULTS_DISCLAIMER = (
    "Educational information only, not tax, legal, employment, or financial advice, and not a recommendation to accept, "
    "reject, or negotiate an offer. Counted pay uses only the dollars and percents you type. Income tax, payroll tax, "
    "and the tax treatment of a bonus or a match are not estimated, so a higher counted pay is not a higher paycheck. "
    "The bonus is that percent of the same year's salary, so it grows when you type a raise. A flat amount that should "
    "not grow can be typed as other employer cash, with the bonus percent at zero. The match assumes you contribute at "
    "least the cap you typed. It is employer cash for that year. It is not a balance, a fund, or a return. Health is the "
    "monthly premium you pay, times 12, and it does not grow with the raise. Commute is days per week, times weeks worked, "
    "times the daily cost you type. It is not a route and it does not use an address. A signing bonus is counted only in "
    "year 1, and only when the stay covers the months you said are required to keep it. A shorter stay counts it as given "
    "back. Raises compound once a year from the original salary, rounded to the cent, and they are assumptions you typed, "
    "not a promise from an employer. Talk with a qualified person before you rely on this for a decision."
)

CHECKOUT_DISCLAIMER = (
    "You're buying access to a software report. We don't tell you which offer to accept, and we don't guarantee any "
    f"salary, bonus, match, or gap. One-time charge of ${PRICE_DOLLARS}. No subscription. 7-day refund on request."
)

RULES_BANNER = (
    "Counted pay uses only the dollars and percents you type. Income tax is not estimated. "
    "A retirement match is employer cash for that year, not a return on an investment."
)

CTA = "Compare the offers (free)"
UNLOCK_BUTTON = f"Unlock the full report — ${PRICE_DOLLARS}"
CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
TERMS_CHECKBOX = "I agree to the Terms of Service."
LOCK_TITLE = f"Full offer report — one-time ${PRICE_DOLLARS}"

METHOD_PARAGRAPHS = (
    "You type two offers. The worksheet never needs an employer name, a Social Security number, a home address, or a payroll login.",
    "Counted pay for a year is salary, plus bonus, plus retirement match, plus other employer cash, plus a signing bonus when it is kept, "
    "minus health premiums, minus commute. Paycheck dollars on the report are the same total without the match and without the other employer cash, "
    "so the match is not presented as money in a paycheck.",
    "The bonus is the percent you type times that year's salary, rounded to the cent. "
    "The match is salary times the cap percent times the match rate. Dollar-for-dollar up to 4% of salary is a match rate of 100 and a cap of 4. "
    "Half of the first 6% is a match rate of 50 and a cap of 6. The worksheet assumes you contribute at least that cap. It does not choose a contribution for you.",
    "A raise is applied to the original salary: year 3 at 3% is the original salary times 1.03 twice, then rounded to the cent. "
    "Bonus and match are recalculated from that rounded salary. Health, commute, other employer cash, and the signing bonus do not grow. "
    "The signing bonus is included only in year 1, and only if years times 12 is at least the number of months you said are required to keep it.",
    "The hourly figure is year-1 salary plus year-1 bonus, divided by hours per week times weeks worked, rounded to the cent. The match is not in that figure.",
    "A check you can do by hand on the sample. Current role: $92,000 plus a 5% bonus is $4,600. A dollar-for-dollar match up to 4% is $3,680. "
    "Health at $210 a month is $2,520. Five commute days for 48 weeks at $18 is $4,320. Counted pay in year 1 is $93,440. "
    "New offer year 1, with the $8,000 signing bonus kept, is $123,602. The year-1 gap is $30,162.",
    "Nothing here is a benefits statement, a pay stub, or an offer letter. Two offers in the same year can face different taxes. This worksheet does not estimate that difference.",
)

SOURCES = (
    ("BLS: Employer Costs for Employee Compensation",
     "https://www.bls.gov/news.release/ecec.nr0.htm"),
)

QUESTIONS = (
    "Is the bonus a typical year, or a high year you typed as if it will repeat?",
    "Does the match require a contribution you will actually make?",
    "Is the health figure the premium you pay, not the amount the employer pays?",
    "Is the commute a daily cost you chose, for the days you actually travel?",
    "Will the stay you typed be long enough to keep the signing bonus?",
    "Are the raises assumptions you typed, rather than amounts written into an offer?",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")


AVOID_WORDS = (
    "you should take",
    "we recommend",
    "guaranteed",
    "best offer",
    "take the job",
    "after tax",
    "take-home",
)
