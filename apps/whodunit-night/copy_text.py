"""User-facing copy. Legal pages are read from disk."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_DOLLARS

HEADLINE = "Whodunit Night"
QUIET_LINE = "Adults 18+ only. A printable party mystery, written as fiction."
TAGLINE = "A custom murder-mystery kit for your table. Solvable on purpose."
ALT_TAGLINE = "Naughty is the default. A less naughty, PG-13 tone is one switch."

BULLETS = (
    "For adults. You confirm you are 18 or older, and that every guest is too.",
    "First names or nicknames, an adult age range, and an optional joke. No photos, last names, or contact info.",
    "We lock a fair plot first (one culprit, everyone else cleared), then write the kit.",
    "Free preview: the cast and the opening scene. The full printable kit is a one-time $19.",
    "No workplace edition. No public gallery of real names.",
)

FICTION_DISCLAIMER = (
    "This is fiction for party fun; no guest has actually done anything; any resemblance is for laughs."
)
AI_LABEL = "AI-assisted."

CONTENT_WARNING = (
    "Content warning: Naughty is the default. Jokes can be sexual, crude, or mean, and this mode does not "
    "block joke topics. It is still obvious fiction about made-up characters. Do not tell your guests these "
    "plots are true. No sexual content involving anyone under 18. This app is for adults 18 and older only."
)

TAMER_NOTE = (
    "Less naughty is a PG-13 tone: sharp banter, no graphic violence, and no explicit scenes. "
    "It is still fiction for adults, and everyone at the table still has to be 18 or older."
)

HOST_CHECKBOX = "I am 18 or older."
GUEST_CHECKBOX = (
    "Every guest is 18 or older, and I have their OK to use the first names or nicknames and the optional jokes I type."
)
WARNING_CHECKBOX = "I read the content warning. I still want the naughty tone."
TERMS_CHECKBOX = "I agree to the Terms of Service."

REFUND_TERMS = (
    f"One-time ${PRICE_DOLLARS}. No subscription. If a kit is broken or unusable, regenerate it free. "
    "If the new kit is still unusable, email retirementaudit@gmail.com and we will refund the "
    f"${PRICE_DOLLARS}. Read the terms before you pay."
)

CHECKOUT_BUTTON = f"Continue to ${PRICE_DOLLARS} checkout"
UNLOCK_BUTTON = f"Unlock the full kit — ${PRICE_DOLLARS}"

SHORT_DISCLAIMER = (
    f"{FICTION_DISCLAIMER} {AI_LABEL} Adults 18 and older only. Read the kit before you share it. "
    "AI-assisted wording can be wrong."
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")
