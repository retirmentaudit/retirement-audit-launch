"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Debt Payoff Planner"
QUIET_LINE = "Educational information only, not financial, credit, or legal advice."
TAGLINE = "See what snowball, avalanche, and minimum payments do to the balances you type."
ALT_TAGLINE = "A free preview of the interest and the months. The month-by-month plan is a one-time payment."

BULLETS = (
    "Type a nickname, balance, APR, and the minimum from each statement. No card numbers and no login.",
    "Compare three paths: pay the minimums, send extra dollars to the highest APR, or send them to the smallest balance.",
    "The free preview shows which of those paths charges less interest, and how many months it takes, on your numbers.",
    f"The month-by-month schedule, extra-payment table, and PDF are a one-time ${PRICE_DOLLARS}. No subscription.",
)

LANDING_STRIP = (
    "Educational information only. Not financial, credit, tax, or legal advice. We are not a lender, credit counselor, "
    "debt-settlement company, or credit-repair service, and we are not affiliated with any card issuer or government agency. "
    "Results use only the balances, rates, and payments you enter."
)

SHORT_DISCLAIMER = (
    "Educational information only — not financial, credit, tax, or legal advice. Debt Payoff Planner is independent "
    "software. It is not a lender, credit counselor, debt-settlement company, or credit-repair service. "
    "We don't contact creditors and we don't guarantee any interest savings, payoff date, or credit result."
)

RESULTS_DISCLAIMER = (
    "Educational information only, not financial, credit, tax, or legal advice. "
    "These figures are general information from the balances, APRs, and payments you typed. Interest is estimated "
    "once a month at APR divided by 12, then rounded to the cent. Many card issuers use a daily rate and an average "
    "daily balance, so a real statement will differ. The worksheet assumes you add no new charges and that each row "
    "is its own account. It is not a credit score, a consolidation offer, or a promise that a creditor will accept "
    "a payment. For help with a budget or a debt you cannot pay, talk to a nonprofit credit counselor or another "
    "qualified professional. We don't know your full situation."
)

CHECKOUT_DISCLAIMER = (
    "You're buying access to a software report. We don't contact creditors, negotiate a balance, or guarantee any "
    f"interest savings, payoff date, or credit result. One-time charge of ${PRICE_DOLLARS}. No subscription. "
    "7-day refund on request."
)

RULES_BANNER = (
    "Interest here is APR divided by 12, applied once a month. A statement that uses a daily rate will not match to the cent."
)

CTA = "Run my numbers (free)"
UNLOCK_BUTTON = f"Unlock the full schedule — ${PRICE_DOLLARS}"
CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
TERMS_CHECKBOX = "I agree to the Terms of Service."

METHOD_PARAGRAPHS = (
    "You type each balance. Use a nickname. The worksheet never needs a card number, an account number, or a login.",
    "Each month we add interest of balance times APR divided by 12, round that interest to the nearest cent, then "
    "apply the payment. This is simpler than the daily periodic rate many issuers use (APR divided by 365 or 360, "
    "applied to an average daily balance). A grace period can also make new purchases interest-free when you pay "
    "the statement in full. Those rules are why a real statement can differ.",
    "Minimum only pays each minimum you typed and, once a balance hits zero, stops paying it. The extra amount is "
    "not included. That path is the baseline.",
    "Avalanche pays every minimum, then sends the extra amount to the highest APR still open. Snowball does the "
    "same with the smallest balance. When a balance reaches zero, its minimum is added to the extra amount in later "
    "months. On a single credit card, the amount you pay above the minimum generally has to go to the highest-rate "
    "balance first. Separate accounts are different: you choose which account receives an extra payment.",
    "If a minimum is below the first month of interest, that balance grows until a larger payment reaches it. If no "
    "balance falls for 36 months, we stop. We do not project a growing balance out to 50 years. The cap on a path "
    "that is still falling is 600 months.",
)

SOURCES = (
    ("CFPB: How does a card issuer calculate interest?",
     "https://www.consumerfinance.gov/ask-cfpb/how-does-my-credit-card-company-calculate-the-amount-of-interest-i-owe-en-51/"),
    ("CFPB: What is a daily periodic rate?",
     "https://www.consumerfinance.gov/ask-cfpb/what-is-a-daily-periodic-rate-on-a-credit-card-en-46/"),
)

QUESTIONS = (
    "Does each minimum match the latest statement, including any amount past due?",
    "Will you stop adding new charges to these balances? This worksheet assumes the balances only change by the payments you typed.",
    "Does any APR end soon, such as a promotional rate? If it will change, run the numbers again at the later rate.",
    "Is the payment you typed the amount the statement requires, or an amount you chose?",
    "This worksheet does not include rent, food, or other bills. A payment that clears a balance on paper still has to fit the rest of a budget.",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")


AVOID_WORDS = (
    "guarantee savings",
    "improve your credit",
    "credit repair",
    "raise your score",
    "debt settlement",
    "pay for delete",
    "we negotiate",
    "wipe your debt",
)
