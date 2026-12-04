"""User-facing copy. Legal blocks are exact; tests check they appear where required."""

from __future__ import annotations

from pathlib import Path

from billing import PLAN_PRICE_LABEL
from thresholds import MAX_LARGEST_NOTARY_SHARE, MIN_DISTINCT_NOTARIES, MIN_PAID_JOBS, MIN_POOLED_JOBS, POOL_WINDOW_MONTHS

HEADLINE = "Notary Payment Tracker (working name)"
TERMS_VERSION = "2026-12-draft"
SIGNUP_CHECKBOX = "I agree to the Terms of Service and Privacy Policy, and I confirm I am 18 or older."
VERIFY_NOTICE = (
    "We email you a confirmation link. One account per email. "
    "Logging jobs, pooling, and company figures stay closed until that email is confirmed."
)
VERIFY_GATE = (
    "Confirm your email before you log jobs, turn on pooling, or view company figures. "
    "Open the confirmation message, then log in again."
)
CONTACT_EMAIL = "retirementaudit@gmail.com"
AVERAGE_LABEL = "Average days to payment (paid jobs only)"
QUIET_LINE = "User-reported figures only. Not a statement of fact about any company. Not legal or financial advice."
TAGLINE = "Log your signing jobs, then look up how long a company has taken to pay."
ALT_TAGLINE = "Anonymous figures from notaries who choose to pool their own jobs."

BULLETS = (
    "Keep a private log: company, job date, fee, and the date you were paid.",
    "Your own totals stay on your account, including money still outstanding.",
    "Pooling is off unless you turn it on. You can turn it off later.",
    f"The job log and the company lookup are free. An annual plan ({PLAN_PRICE_LABEL}) is not available in this version.",
)

LANDING_STRIP = (
    "Informational only. Not legal or financial advice. Figures are user-reported and not verified. "
    "They are not a statement of fact about any company. Notary Payment Tracker is independent software and is "
    "not a signing company, a lender, or a notary association."
)

SHORT_DISCLAIMER = (
    "Informational only — not legal or financial advice. Figures are user-reported, not verified, and are "
    "not a statement of fact about any company. Notary Payment Tracker does not tell you whether to accept a job."
)

LOOKUP_DISCLAIMER = (
    "These figures are computed only from jobs notaries chose to include. The data is user-reported, not verified, "
    "and is not a statement of fact about any company. Informational only. Not legal or financial advice."
)

POOL_EXPLANATION = (
    "Pooling is off by default. If you turn it on, your jobs are combined with other notaries' jobs for the same "
    "company. The lookup shows only the combined numbers: average days to payment for paid jobs, the share paid within "
    "30, 60, and 90 days, the share still unpaid after 90 days, and ranges for how many jobs are included. "
    "Your name, your email, your fees, and the date of each job are not shown. Days and percentages are rounded. "
    f"A company is listed only after at least {MIN_POOLED_JOBS} pooled jobs from the last {POOL_WINDOW_MONTHS} months, "
    f"from at least {MIN_DISTINCT_NOTARIES} notaries, with at least {MIN_PAID_JOBS} of those jobs paid, and only when "
    f"no notary is more than {int(MAX_LARGEST_NOTARY_SHARE * 100)}% of that pool. "
    "Only a confirmed email is included, and only after the account is at least 7 days old and has logged at least 3 jobs. "
    "Turn pooling off whenever you want. "
    "Your jobs leave the figures. Your private log stays."
)

ATTESTATION = "I attest that this entry is accurate and from my own signing job."

NOT_ENOUGH = "Not enough data yet"
NOT_ENOUGH_DETAIL = (
    f"A figure is shown only after at least {MIN_POOLED_JOBS} pooled jobs from the last {POOL_WINDOW_MONTHS} months, "
    f"from at least {MIN_DISTINCT_NOTARIES} notaries, including at least {MIN_PAID_JOBS} paid jobs, and only when "
    f"no notary accounts for more than {int(MAX_LARGEST_NOTARY_SHARE * 100)}% of those jobs."
)

RESPONSE_SAVED = "Saved for review. This message is not shown on the company lookup."
PLAN_CAPTION = "Not available in this version. The job log and company lookup are free. No payment is collected."
PLAN_BUTTON = f"Annual plan — {PLAN_PRICE_LABEL}"

METHOD_PARAGRAPHS = (
    "You enter each signing job yourself: the company, the job date, the fee, and the date paid if you have been paid. "
    "There is no comment box and no star rating.",
    "Days to payment for a paid job are the date paid minus the job date. A job with no paid date is unpaid. "
    "The share still unpaid after 90 days counts jobs that are unpaid and whose job date is more than 90 days ago. "
    "The average uses paid jobs only, and it is shown only when at least "
    f"{MIN_PAID_JOBS} paid jobs are in the pool. The paid count is a range, not an exact number. "
    "Shares use every pooled job in the last "
    f"{POOL_WINDOW_MONTHS} months as the denominator. A recent unpaid job is in that denominator and in none of the "
    "paid-within shares, so it pulls those percentages down. It is not included in the average.",
    f"Those numbers are published only when the pool has at least {MIN_POOLED_JOBS} jobs from at least "
    f"{MIN_DISTINCT_NOTARIES} notaries, at least {MIN_PAID_JOBS} of them paid, and no notary contributed more than "
    f"{int(MAX_LARGEST_NOTARY_SHARE * 100)}% of the jobs. "
    "The average is rounded to the nearest 5 days. Each share is rounded to the nearest 5 percentage points. "
    "The sample is shown as a range, such as 10-24, rather than an exact count. Only jobs from the last "
    f"{POOL_WINDOW_MONTHS} months are counted.",
    "The stored name keeps a trailing LLC or Inc., so those endings are not treated as the same company. "
    "Search suggestions can still offer a similar name with the ending ignored. You can pick a name that is "
    "already published, or a name you have used before.",
    "Company figures include a job only when that notary confirmed their email, the account is at least 7 days old, "
    "and they have logged at least 3 jobs. One account per confirmed email. Disposable email addresses are not accepted, "
    "and there is a daily cap on new accounts.",
    "A company can send a correction request. We may review it. It is not posted on the lookup.",
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")
