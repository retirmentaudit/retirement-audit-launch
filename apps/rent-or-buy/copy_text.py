"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Rent or Buy Check"
QUIET_LINE = "Educational information only, not real estate, mortgage, tax, or investment advice."
TAGLINE = "Compare renting and buying with the price, rent, and assumptions you type."
ALT_TAGLINE = "A free preview of the wealth gap. The year-by-year check and the what-ifs are a one-time payment."

BULLETS = (
    "Enter a home price, a down payment, a mortgage rate, a rent, and how long you might stay.",
    "The free preview shows the first-year monthly cash for each path and who finishes ahead if the home is sold at the end.",
    "You can change maintenance, selling costs, appreciation, and rent growth. Each one is your assumption, not a forecast.",
    f"The year-by-year table, the what-ifs, and a PDF are a one-time ${PRICE_DOLLARS}. No subscription.",
)

LANDING_STRIP = (
    "Educational information only. Not real estate, mortgage, tax, legal, or investment advice. We are not a lender, "
    "mortgage broker, real-estate agent, or tax advisor, and we are not affiliated with any lender or government agency. "
    "The result is arithmetic on your assumptions, not a prediction of prices and not a recommendation."
)

SHORT_DISCLAIMER = (
    "Educational information only — not real estate, mortgage, tax, legal, or investment advice. Rent or Buy Check is "
    "independent software. It is not a lender, broker, agent, or tax advisor, and it is not a recommendation to rent "
    "or buy. We don't arrange loans, list homes, or guarantee any price, payment, or wealth outcome."
)

RESULTS_DISCLAIMER = (
    "Educational information only, not real estate, mortgage, tax, legal, or investment advice, and not a recommendation "
    "to rent or buy. These figures are general information from the numbers you typed. Dollars are nominal: they are not adjusted for "
    "inflation. The mortgage payment is the standard fixed payment that amortizes the loan you described. The home's "
    "assumed value steps up once a year at the appreciation rate you typed, which is not a forecast. Wealth is what "
    "is left if the home is sold at that assumed value, after the selling costs you typed and the remaining balance, "
    "plus cash that was not spent on housing and that earned the return you typed. That return is an assumption for "
    "the comparison, not a suggestion to buy any investment. Tax deductions, credits, and the standard deduction are "
    "not included. Repairs beyond the maintenance percent, renovations, and a lender's decision are not included. "
    "Talk with a housing counselor, tax professional, or other qualified advisor before you rely on this for a decision."
)

CHECKOUT_DISCLAIMER = (
    "You're buying access to a software report. We don't arrange a mortgage, represent you in a purchase, or "
    f"guarantee any payment, price, tax result, or wealth outcome. One-time charge of ${PRICE_DOLLARS}. "
    "No subscription. 7-day refund on request."
)

RULES_BANNER = (
    "Placeholders are not local tax rates or price forecasts. Replace every assumption you can with a figure from a bill, a quote, or your own plan."
)

CTA = "Compare rent and buy (free)"
UNLOCK_BUTTON = f"Unlock the year-by-year check — ${PRICE_DOLLARS}"
CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
TERMS_CHECKBOX = "I agree to the Terms of Service."

METHOD_PARAGRAPHS = (
    "The loan amount is the home price minus the down payment you typed. Closing costs are a percent of the price, "
    "paid in cash at the start, and they are not added to the loan.",
    "The mortgage payment is principal times r(1+r)^n divided by ((1+r)^n minus 1), where r is the annual rate "
    "divided by 12 and n is the term in months. Interest each month is the remaining balance times r, rounded to "
    "the cent. The last payment is smaller if rounding leaves a few cents. A rate of zero is principal divided by "
    "the number of months.",
    "Property tax, home insurance, and maintenance for a later year are the year-1 amounts grown by the same "
    "appreciation rate you typed for the home. Maintenance in year 1 is the maintenance percent times the price. "
    "HOA stays flat. Rent steps up once a year at the rent-growth rate you typed. Renter insurance stays flat.",
    "Private mortgage insurance, if you typed a monthly amount, is charged only while the estimated balance is above "
    "80 percent of the purchase price. That is a simplification of borrower-requested cancellation for many "
    "conventional loans. FHA and other loans follow different rules. With a down payment of 20 percent or more, "
    "the starting balance is already at or below that line, so a PMI amount is not charged.",
    "Wealth is compared at each year-end as if you sold that year. Selling costs are the percent you typed, taken "
    "from the assumed value. The renter is treated as investing the down payment and closing costs the buyer spent. "
    "Each month, whoever spends less on housing is treated as investing the difference. Invested cash compounds "
    "monthly from the annual return you typed, and a deposit starts earning the following month. The return can be "
    "zero. It is not a forecast and not a recommendation to invest.",
    "The break-even year is the first year-end where the owner's estimated wealth is at least the renter's. If that "
    "never happens inside the horizon, the worksheet says so. Neither result is a recommendation to rent or to buy.",
)

SOURCES = (
    ("CFPB: Owning a home", "https://www.consumerfinance.gov/owning-a-home/"),
    ("CFPB: What is private mortgage insurance?",
     "https://www.consumerfinance.gov/ask-cfpb/what-is-private-mortgage-insurance-en-122/"),
    ("CFPB: When can PMI be removed?",
     "https://www.consumerfinance.gov/ask-cfpb/when-can-i-remove-private-mortgage-insurance-pmi-from-my-loan-en-202/"),
    ("IRS Publication 530, homeowner tax information (general; this worksheet does not apply it)",
     "https://www.irs.gov/publications/p530"),
)

QUESTIONS = (
    "How long do you actually expect to stay? Selling costs in the early years are a large part of the result.",
    "Does the property tax match a bill or a local rate you looked up, or is it still a placeholder?",
    "If the down payment is under 20 percent, what monthly mortgage insurance did a lender quote? FHA loans are outside this PMI shortcut.",
    "What happens in the what-if table if appreciation is zero, or if you leave sooner?",
    "A payment that fits this worksheet can still fail a lender's rules. This check does not know your income, your other debts, or whether anyone would approve a loan.",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")


AVOID_WORDS = (
    "you should buy",
    "you should rent",
    "guaranteed return",
    "risk-free",
    "beat the market",
    "tax savings",
    "we approve",
)
