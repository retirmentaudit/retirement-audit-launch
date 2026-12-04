"""User-facing copy. Legal pages are read from disk."""

from __future__ import annotations

from pathlib import Path

from checkout import PRICE_LABEL

HEADLINE = "Whodunit Night"
QUIET_LINE = "For players 18 and older. A printable party mystery, written as fiction."
TAGLINE = "AI-assisted printable party game kits. Solvable on purpose."
ALT_TAGLINE = "PG-13 is the default. Cheeky party humor is opt-in."

BULLETS = (
    "For players 18 and older. You confirm that you are, and that every guest is too.",
    "First names or nicknames, an adult age range, and an optional joke. No photos, last names, or contact info.",
    "We lock a fair plot first (one culprit, everyone else cleared), then write the kit.",
    f"Free preview: the cast and the opening scene. The full printable kit is a one-time ${PRICE_LABEL}.",
    "No workplace edition. No public gallery of real names.",
)

FICTION_DISCLAIMER = (
    "This is fiction for party fun; no guest has actually done anything; any resemblance is for laughs."
)
AI_LABEL = "AI-assisted."

CONTENT_WARNING = (
    "Content warning: Cheeky party humor is opt-in. Expect cheeky innuendo about fictional characters. "
    "It does not include explicit sexual content, nudity, or fetish material. "
    "Nothing in the kit is a true story about your guests. Everyone playing is 18 or older."
)

TAMER_NOTE = (
    "PG-13 is the default: sharp banter about fictional characters, with no explicit scenes. "
    "Everyone playing is 18 or older."
)

HOST_CHECKBOX = "I am 18 or older."
GUEST_CHECKBOX = (
    "Every guest is 18 or older, and I have their OK to use the first names or nicknames and the optional jokes I type."
)
WARNING_CHECKBOX = "I read the content warning. I still want cheeky party humor."
TERMS_CHECKBOX = "I agree to the Terms of Service."

REFUND_TERMS = (
    f"One-time ${PRICE_LABEL}. No subscription. If a kit is broken or unusable, regenerate it free. "
    "If the new kit is still unusable, email retirementaudit@gmail.com and we will refund the "
    f"${PRICE_LABEL}. Read the terms before you pay."
)

CHECKOUT_BUTTON = f"Continue to ${PRICE_LABEL} checkout"
UNLOCK_BUTTON = f"Unlock the full kit — ${PRICE_LABEL}"

SHORT_DISCLAIMER = (
    f"{FICTION_DISCLAIMER} {AI_LABEL} For players 18 and older. Read the kit before you share it. "
    "AI-assisted wording can be wrong."
)

_LEGAL = Path(__file__).resolve().parent / "legal"


def terms_markdown() -> str:
    return (_LEGAL / "terms.md").read_text(encoding="utf-8")


def privacy_markdown() -> str:
    return (_LEGAL / "privacy.md").read_text(encoding="utf-8")
