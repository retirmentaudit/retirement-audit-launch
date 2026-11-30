"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Refinance Break-Even"
QUIET_LINE = "Educational information only, not mortgage, tax, or legal advice."
TAGLINE = "See when a refinance actually costs less than keeping the loan you already have."
ALT_TAGLINE = "A free preview of the payment and the break-even. The month-by-month report is a one-time payment."

BULLETS = (
    "Type the payoff balance, the rate, and the payments still left. No loan number and no login to a servicer.",
    "The free preview shows the new principal-and-interest payment, the simple cash break-even, and whether you are ahead after the years you expect to keep it.",
    "Ahead means cash you have paid plus the balance you still owe. A lower payment can still leave you behind if the new loan runs longer.",
    f"The full schedule, the rate and term what-ifs, and a PDF are a one-time ${PRICE_DOLLARS}. No subscription.",
)

LANDING_STRIP = (
    "Educational information only. Not mortgage, tax, legal, or financial advice, and not a recommendation to refinance. "
    "We are not a lender, mortgage broker, or loan servicer, and we are not affiliated with any lender or government agency. "
    "Results use only the balance, rates, term, and closing costs you enter. This is not a Loan Estimate or a Closing Disclosure."
)

SHORT_DISCLAIMER = (
    "Educational information only — not mortgage, tax, legal, or financial advice. Refinance Break-Even is independent "
    "software. It is not a lender, broker, or servicer, and it is not a recommendation to refinance. "
    "We don't lock a rate, take an application, or guarantee any payment, interest, or break-even date."
)

RESULTS_DISCLAIMER = (
    "Educational information only, not mortgage, tax, legal, or financial advice, and not a recommendation to refinance. "
    "These figures are principal and interest only, from the balance, rates, and terms you typed. Taxes, insurance, "
    "and mortgage insurance are not included. A fixed rate is assumed for the whole term. An adjustable rate is not modeled. "
    "Each month's interest is the balance times the APR divided by 12, rounded to the cent. The regular payment is the "
    "standard payment that would pay the loan off over the term you typed, and the last payment can differ by a few dollars "
    "because of that rounding. Closing costs should be costs the refinance causes. Prepaids you would pay anyway, such as "
    "an escrow deposit for taxes you already owe, make the break-even look worse if you include them. A rate that is not "
    "locked can change. This is not a Loan Estimate, a Closing Disclosure, or a promise that a lender will approve a loan. "
    "Talk with a housing counselor or another qualified professional before you rely on this for a decision."
)

CHECKOUT_DISCLAIMER = (
    "You're buying access to a software report. We don't arrange a mortgage, lock a rate, or guarantee any payment, "
    f"interest savings, or break-even date. One-time charge of ${PRICE_DOLLARS}. No subscription. 7-day refund on request."
)

RULES_BANNER = (
    "Principal and interest only. Interest is the APR divided by 12, rounded to the cent. Taxes, insurance, and mortgage insurance are not in the payment."
)

CTA = "Run my numbers (free)"
UNLOCK_BUTTON = f"Unlock the full report — ${PRICE_DOLLARS}"
CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
TERMS_CHECKBOX = "I agree to the Terms of Service."
LOCK_TITLE = f"Full break-even report — one-time ${PRICE_DOLLARS}"

METHOD_PARAGRAPHS = (
    "You type the payoff balance, not a loan number. The worksheet never needs an account number, a Social Security number, or a servicer password.",
    "The regular payment is the standard fixed payment: balance times the monthly rate, divided by one minus (1 plus that rate) to the minus term. "
    "The monthly rate is the APR divided by 12. At 0% the payment is the balance divided by the number of months. "
    "A check you can do by hand: a $200,000 loan at 6% for 30 years has a principal-and-interest payment of $1,199.10 here. "
    "The last payment can be a few dollars higher or lower, because each month's interest is rounded to the cent and the final month clears whatever is left.",
    "Each month we add interest of balance times APR divided by 12, round that interest to the cent, then apply the payment. "
    "An extra amount you type is added on top of the regular payment and goes to principal. The simple break-even ignores extra payments. "
    "It is the cash you pay at closing divided by how much the regular payment drops, rounded up to a whole month. "
    "If the new payment is not lower, that simple count does not exist.",
    "The other break-even is the one that counts when the term changes. After each month we add up the cash you have paid and the balance you still owe. "
    "Refinancing is ahead in the first month where that total is lower on the new loan. "
    "Cash at closing is included on day one. Closing costs added to the balance are included because the new loan starts higher. "
    "A longer term can cut the payment and still leave you behind, because you owe the balance for more months. "
    "The 'after N years' figure uses the years you typed, or the month the longer loan ends if that comes first.",
    "We do not estimate taxes, insurance, mortgage insurance, or how a lender prices a rate. Points you pay to lower the rate belong in the closing costs you type, and the rate you type should be the rate after those points.",
)

SOURCES = (
    ("CFPB: Is there such a thing as a no-closing-cost refinance?",
     "https://www.consumerfinance.gov/ask-cfpb/is-there-such-a-thing-as-a-no-cost-or-no-closing-loan-or-refinancing-en-141/"),
    ("CFPB: What costs come with taking out a mortgage?",
     "https://www.consumerfinance.gov/ask-cfpb/what-costs-come-with-taking-out-a-mortgage-en-153/"),
    ("CFPB: Compare loan offers",
     "https://www.consumerfinance.gov/owning-a-home/compare/compare-loan-estimates/"),
)

QUESTIONS = (
    "Is the balance the payoff amount on a statement, not a guess from an old closing paper?",
    "Did you leave out escrow deposits for taxes and insurance you would pay even if you kept the current loan?",
    "Is the new rate locked, or a quote that can change before closing?",
    "Will you sell or refinance again before the month this worksheet says you pull ahead?",
    "Does the payment you expect from a servicer include taxes and insurance? This worksheet does not.",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")


AVOID_WORDS = (
    "guaranteed savings",
    "you should refinance",
    "we recommend you refinance",
    "rate is locked",
    "approved",
    "lowest rate",
    "no closing costs",
)
