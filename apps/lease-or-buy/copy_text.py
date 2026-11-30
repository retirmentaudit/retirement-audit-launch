"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Lease or Buy Check"
QUIET_LINE = "Educational information only, not auto, tax, or legal advice."
TAGLINE = "Compare a lease quote and a loan on the car price you type, over the same months."
ALT_TAGLINE = "A free preview of which path costs less. The payment build-up and the what-ifs are a one-time payment."

BULLETS = (
    "Type the MSRP, the selling price, the lease residual, and the loan terms. No VIN and no dealer login.",
    "The free preview shows both monthly payments and which path costs less over the lease term, after a sale of the financed car.",
    "A lower lease payment can still cost more once you hand the car back. The gap uses the depreciation and miles you type.",
    f"The payment build-up, mileage and depreciation what-ifs, and a PDF are a one-time ${PRICE_DOLLARS}. No subscription.",
)

LANDING_STRIP = (
    "Educational information only. Not auto-finance, tax, legal, or financial advice, and not a recommendation to lease or buy. "
    "We are not a dealer, lessor, lender, or broker, and we are not affiliated with any carmaker, dealer, or government agency. "
    "Results use only the prices, rates, and miles you enter. This is not a lease contract or a credit decision."
)

SHORT_DISCLAIMER = (
    "Educational information only — not auto-finance, tax, legal, or financial advice. Lease or Buy Check is independent "
    "software. It is not a dealer, lessor, lender, or broker, and it is not a recommendation to lease or buy. "
    "We don't arrange credit, quote a residual, or guarantee any payment or cost."
)

RESULTS_DISCLAIMER = (
    "Educational information only, not auto-finance, tax, legal, or financial advice, and not a recommendation to lease or buy. "
    "We are not a dealer, lessor, or lender. "
    "The lease payment here is monthly depreciation plus a rent charge. Depreciation is the amount financed minus the residual, "
    "divided by the term. The residual is the percent you type, times the MSRP, not times the selling price. "
    "The rent charge uses the industry money-factor shortcut: the APR percent you type, divided by 2,400. "
    "That shortcut is not the legal APR of a lease, and a contract can use a different factor. "
    "Sales tax is the percent you type, added each month on the lease and once on the selling price of the loan. "
    "Your state may tax a different amount. This is not a figure for a tax return. "
    "The buy path assumes you sell the car at the end of the lease term. The resale value is the selling price reduced "
    "by the annual depreciation percent you type, compounded. It is not an offer from a buyer. "
    "A trade-in, wear-and-tear charges, and an early-termination fee are not included. "
    "The assumed return on cash that one path ties up is your assumption for the comparison, not a forecast and not a suggestion "
    "to buy any investment. Talk with a qualified professional before you rely on this for a decision."
)

CHECKOUT_DISCLAIMER = (
    "You're buying access to a software report. We don't arrange a lease or a loan, and we don't guarantee any payment, "
    f"residual, tax result, or cost. One-time charge of ${PRICE_DOLLARS}. No subscription. 7-day refund on request."
)

RULES_BANNER = (
    "The lease payment is depreciation plus a rent charge. The rent charge uses APR percent divided by 2,400, which is not a legal APR."
)

CTA = "Run my numbers (free)"
UNLOCK_BUTTON = f"Unlock the full breakdown — ${PRICE_DOLLARS}"
CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
TERMS_CHECKBOX = "I agree to the Terms of Service."
LOCK_TITLE = f"Full cost breakdown — one-time ${PRICE_DOLLARS}"

METHOD_PARAGRAPHS = (
    "You type the prices from a quote. Use a nickname for the car. The worksheet never needs a VIN, a driver's license number, or a dealer login.",
    "Adjusted capitalized cost is the selling price, minus the cash you put on the lease, plus the acquisition fee. "
    "The acquisition fee is financed in the lease. The residual is the MSRP times the residual percent you type. "
    "Monthly depreciation is that adjusted cost minus the residual, divided by the number of months, rounded to the cent. "
    "The monthly rent charge is the adjusted cost plus the residual, times the money factor, rounded to the cent. "
    "The money factor is the lease APR percent divided by 2,400. Six percent is a factor of 0.0025. "
    "Tax you type is added on top of that base payment. Cash due at signing in this worksheet is the lease cash plus the first payment. "
    "The disposition fee and any mileage charge are added at the end, not to the monthly payment.",
    "Mileage charge is the miles per year over the allowance, times the term in years, times the cents per mile you type. "
    "Miles under the allowance are not paid back. Wear and tear is not estimated.",
    "The loan payment is the standard fixed payment on the amount financed. Amount financed is the selling price, minus the down payment, "
    "plus the sales tax on the selling price, plus the fees you type. A larger down payment pays more of the tax and fees in cash. "
    "Over the lease term we count the payments you would make and the balance still owed. "
    "Resale value is the selling price times (1 minus your annual depreciation percent), raised to the power of years in the term. "
    "Equity is that resale value, minus the remaining balance, minus a selling cost you type. Equity can be negative.",
    "The net cost of leasing is every lease payment, the cash you put down, the disposition fee, the mileage charge, and, if the lease ties up more cash at signing, the growth of that difference. "
    "The net cost of buying is the down payment, the loan payments during the lease term, minus equity, plus that same growth if the loan ties up more cash at signing. "
    "Growth uses the annual percent you type, divided by 12, compounded monthly. It is an assumption for the comparison, not a return anyone promised. "
    "The comparison stops at the end of the lease. Keeping the financed car longer is a different question, and the report shows the loan's full interest separately.",
)

SOURCES = (
    ("CFPB: What should I know about leasing versus buying a car?",
     "https://www.consumerfinance.gov/ask-cfpb/what-should-i-know-about-leasing-versus-buying-a-car-en-815/"),
    ("CFPB: Auto loans",
     "https://www.consumerfinance.gov/consumer-tools/auto-loans/"),
)

QUESTIONS = (
    "Is the residual a percent of MSRP from the quote, not a percent of the price you negotiated?",
    "Does the monthly payment on the quote already include tax? If it does, set the tax rate to 0 so it is not added twice.",
    "Is the APR you typed the one in the quote? The money factor here is that percent divided by 2,400, and a contract can differ.",
    "A trade-in is not in this worksheet. If you have one, the quote's selling price and cash due need to already reflect it.",
    "The resale value is your depreciation assumption. A buyer, a dealer, or a guide can differ, and this page does not contact them.",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")


AVOID_WORDS = (
    "you should lease",
    "you should buy",
    "best deal",
    "guaranteed",
    "we negotiate",
    "approved",
    "lowest payment",
)
