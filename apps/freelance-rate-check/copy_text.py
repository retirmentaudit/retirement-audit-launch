"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Freelance Rate Check"
QUIET_LINE = "Educational information only, not tax, legal, or employment advice."
TAGLINE = "See the hourly rate that leaves the same leftover as a salary, after the costs and the tax percents you type."
ALT_TAGLINE = "A free preview of that rate. The line-by-line split and the what-ifs are a one-time payment."

BULLETS = (
    "Type a gross salary, billable hours, and the costs you would pay yourself. No Social Security number, no EIN, and no client name.",
    "The free preview shows the hourly rate that leaves at least as much as the salary, plus how a rate you already charge compares.",
    "Self-employment tax uses the 2026 published shares on 92.35% of profit. The income-tax line is a percent you choose. It is not a bracket lookup.",
    f"The full split, the hour and percent what-ifs, and a PDF are a one-time ${PRICE_DOLLARS}. No subscription.",
)

LANDING_STRIP = (
    "Educational information only. Not tax, legal, or employment advice, and not a tax return. "
    "We are not a tax preparer, an enrolled agent, or an employer, and this is not a recommendation to leave a job or to form a company. "
    "Additional Medicare tax, state tax, the standard deduction, credits, and the qualified business income deduction are not included."
)

SHORT_DISCLAIMER = (
    "Educational information only — not tax, legal, or employment advice, and not a tax return. Freelance Rate Check is independent "
    "software. It does not tell you what to charge, and it does not tell you to leave a job. "
    "We don't guarantee any rate, tax, or leftover."
)

RESULTS_DISCLAIMER = (
    "Educational information only, not tax, legal, or employment advice, and not a tax return or a recommendation to leave a job, "
    "raise a rate, or form a company. Employee Social Security is 6.2% of salary up to the wage base you leave in the form. "
    "Employee Medicare is 1.45% of the whole salary. The default wage base is $184,500, the 2026 figure published by the Social Security "
    "Administration, and you can change it. The income-tax set-aside is the percent you type, applied to the full salary. Employee FICA "
    "is not subtracted first. Freelance profit is billings minus the business expenses and the health premium you typed. "
    "Self-employment tax is 12.4% Social Security, up to that same wage base, and 2.9% Medicare, both applied after multiplying profit "
    "by 92.35%. Half of that self-employment tax is subtracted before your set-aside percent. That is the shape of the deduction. "
    "It is not Schedule SE and it is not your return. Additional Medicare tax, state income tax, the standard deduction, tax credits, "
    "and the qualified business income deduction are not included. The rate is raised to the next cent so the freelance leftover is at "
    "least the salary leftover. A monthly or quarterly set-aside on the paid report is an even split of this worksheet's annual figure. "
    "It is not an IRS voucher and not a due date. Talk with a qualified tax professional before you rely on this."
)

CHECKOUT_DISCLAIMER = (
    "You're buying access to a software report. We don't prepare a tax return, tell you what to charge, or guarantee any rate, "
    f"tax, or leftover. One-time charge of ${PRICE_DOLLARS}. No subscription. 7-day refund on request."
)

RULES_BANNER = (
    "2026 published shares, unless you change the wage base: Social Security 6.2% employee and 12.4% self-employment, "
    "Medicare 1.45% and 2.9%, self-employment tax on 92.35% of profit. The income-tax percent is one you type."
)

CTA = "Find the rate (free)"
UNLOCK_BUTTON = f"Unlock the full report — ${PRICE_DOLLARS}"
CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
TERMS_CHECKBOX = "I agree to the Terms of Service."
LOCK_TITLE = f"Full rate report — one-time ${PRICE_DOLLARS}"

METHOD_PARAGRAPHS = (
    "You type a gross salary and the costs on each side. The worksheet never needs a Social Security number, an employer identification number, a client name, or a bank login.",
    "On the salary side, Social Security is 6.2% of salary up to the wage base, and Medicare is 1.45% of the whole salary. "
    "Both are rounded to the cent. For 2026 the Social Security Administration set the wage base at $184,500, and 6.2% of that base is $11,439.00. "
    "The set-aside percent is then applied to the full salary. Employee FICA is not deducted before that percent, because employees do not deduct it. "
    "The leftover subtracts those taxes, the set-aside, the health premium you pay as an employee, and other job costs you type.",
    "On the freelance side, billings are the hourly rate times billable hours per week times billable weeks. "
    "Profit is billings minus business expenses minus the health premium you would pay yourself. Retirement contributions are not subtracted on either side, "
    "and an employer match is not added. This compares leftover dollars, not a retirement account.",
    "Self-employment tax uses 92.35% of profit. Social Security is 12.4% of that amount up to the wage base. Medicare is 2.9% with no wage-base limit. "
    "Half of the combined self-employment tax, rounded to the cent, is subtracted, and your set-aside percent is applied to what remains. "
    "The hourly rate starts from that algebra and then moves up by one cent until the freelance leftover is at least the salary leftover. "
    "Additional Medicare tax of 0.9% is not included. State tax, the standard deduction, credits, and the qualified business income deduction are not included. "
    "If you want a rough allowance for any of those, raise the set-aside percent. That is still a percent you chose.",
    "A lower set-aside percent raises the salary leftover, so the matching freelance rate can go up. The same percent is used on both sides. "
    "Fewer billable hours raise the rate because the same leftover is spread over fewer hours.",
    "A check you can do by hand on the sample salary. $90,000, a 22% set-aside, $1,800 of employee health, and $2,400 of other job costs. "
    "Social Security is $5,580. Medicare is $1,305. The set-aside is $19,800. The leftover is $59,115. "
    "The sample rate, 22 billable hours a week for 44 weeks, is the smallest cent that leaves at least that much after $3,600 of expenses and $6,600 of self-paid health.",
    "A monthly figure on the paid report is the annual self-employment tax plus the annual set-aside, divided by 12 and rounded to the cent. "
    "The quarterly figure divides the same annual total by 4. Neither one is an IRS estimated-tax voucher.",
)

SOURCES = (
    ("SSA: 2026 Social Security changes",
     "https://www.ssa.gov/news/en/cola/factsheets/2026.html"),
    ("IRS: Social Security and Medicare withholding rates",
     "https://www.irs.gov/taxtopics/tc751"),
    ("IRS: Self-employment tax",
     "https://www.irs.gov/businesses/small-businesses-self-employed/self-employment-tax-social-security-and-medicare-taxes"),
)

QUESTIONS = (
    "Is the salary the gross W-2 pay, before the taxes this worksheet estimates?",
    "Are the hours hours you can invoice, not hours you spend finding work?",
    "Is the freelance health figure a premium you would pay yourself?",
    "Did you choose the set-aside percent, knowing it is not a bracket, a filing status, or a state tax?",
    "Is the wage base the 2026 figure, or a different year you typed on purpose?",
    "Would a qualified tax professional add a deduction, a credit, or a state tax that this worksheet leaves out?",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")


AVOID_WORDS = (
    "you should charge",
    "quit your job",
    "guaranteed",
    "we recommend",
    "incorporate",
    "write off",
    "tax return shows",
)
