"""Copy and screen rules: numbers only, neutral words, disclaimer, no reviews."""

import re
from pathlib import Path

from copy_text import (
    BULLETS,
    HEADLINE,
    LANDING_STRIP,
    LOOKUP_DISCLAIMER,
    NOT_ENOUGH,
    POOL_EXPLANATION,
    QUIET_LINE,
    RESPONSE_SAVED,
    SHORT_DISCLAIMER,
    TAGLINE,
    privacy_markdown,
    terms_markdown,
)

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[1]
INTERFACE = (APP / "interface.py").read_text(encoding="utf-8")

# Whole words or phrases. The test file is the only place these are listed.
FORBIDDEN = (
    "scam",
    "deadbeat",
    "dead beat",
    "worst",
    "fraud",
    "crook",
    "thief",
    "thieves",
    "dishonest",
    "unethical",
    "ripoff",
    "rip-off",
    "beware",
    "red flag",
    "slow-pay",
    "slow pay",
    "stiffed",
    "swindle",
    "nonpayer",
    "non-payer",
    "lawsuit",
    "criminal",
)


def _source_text() -> str:
    """User-facing copy only. The name blocklist lives in engine.py and the migration."""
    paths = [
        APP / "copy_text.py",
        APP / "interface.py",
        APP / "app.py",
        APP / "README.md",
        APP / "ADMIN_REVIEW.md",
        APP / "legal" / "terms.md",
        APP / "legal" / "privacy.md",
        ROOT / "README.md",
    ]
    return "\n".join(path.read_text(encoding="utf-8") for path in paths).lower()


def test_user_facing_copy_has_no_accusations():
    text = _source_text()
    for word in FORBIDDEN:
        assert re.search(rf"\b{re.escape(word)}\b", text) is None, word


def test_there_is_no_review_or_rating_field_on_a_job():
    add = INTERFACE[INTERFACE.index("def _add_job"):INTERFACE.index("def _edit_job")]
    edit = INTERFACE[INTERFACE.index("def _edit_job"):INTERFACE.index("def _lookup(")]
    lookup = INTERFACE[INTERFACE.index("def _lookup("):INTERFACE.index("def _render_score")]
    for chunk in (add, edit, lookup):
        assert "text_area" not in chunk
        assert "rating" not in chunk.lower()
        assert "comment" not in chunk.lower() or "no comment" in chunk.lower()
    assert INTERFACE.count("text_area") == 1
    assert "def _response" in INTERFACE
    assert "ATTESTATION" in add and "ATTESTATION" in edit


def test_disclaimer_phrases_are_exact_and_on_the_lookup():
    for text in (QUIET_LINE, SHORT_DISCLAIMER, LOOKUP_DISCLAIMER, LANDING_STRIP):
        lowered = text.lower()
        assert "user-reported" in lowered
        assert "not verified" in lowered or "not a statement of fact" in lowered
        assert "not a statement of fact" in lowered
        assert "not legal" in lowered
    assert "not verified" in LOOKUP_DISCLAIMER.lower()
    assert "informational only" in LOOKUP_DISCLAIMER.lower()
    lookup = INTERFACE[INTERFACE.index("def _lookup"):INTERFACE.index("def _pooling")]
    assert "_lookup_disclaimer()" in lookup
    disclaimer_fn = INTERFACE[INTERFACE.index("def _lookup_disclaimer"):INTERFACE.index("def _sidebar")]
    assert "LOOKUP_DISCLAIMER" in disclaimer_fn
    assert "expander" not in disclaimer_fn
    footer = INTERFACE[INTERFACE.index("def _footer"):INTERFACE.index("def _lookup_disclaimer")]
    assert "SHORT_DISCLAIMER" in footer
    assert INTERFACE.rstrip().endswith("_footer()")


def test_not_enough_data_and_opt_in_copy():
    assert NOT_ENOUGH == "Not enough data yet"
    assert "off by default" in POOL_EXPLANATION
    assert "leave the figures" in POOL_EXPLANATION
    assert "Your name" in POOL_EXPLANATION
    assert RESPONSE_SAVED.startswith("Saved for review")
    assert "not shown" in RESPONSE_SAVED
    joined = " ".join(BULLETS)
    assert "free" in joined.lower()
    assert "$29.99/yr" in joined


def test_marketing_lines_stay_neutral():
    marketing = " ".join([HEADLINE, TAGLINE, *BULLETS]).lower()
    for word in FORBIDDEN:
        assert word not in marketing


def test_legal_drafts_keep_placeholders_and_the_attestation():
    terms = terms_markdown()
    privacy = privacy_markdown()
    assert "[LEGAL ENTITY NAME, LLC]" in terms and "[LEGAL ENTITY NAME, LLC]" in privacy
    assert "[BUSINESS ADDRESS]" in terms and "[BUSINESS ADDRESS]" in privacy
    assert "South Carolina" in terms and "South Carolina" in privacy
    assert "York County, South Carolina" in terms and "York County, South Carolina" in privacy
    assert "[GOVERNING STATE]" not in terms and "[GOVERNING STATE]" not in privacy
    assert "retirementaudit@gmail.com" in terms
    assert "December 3, 2026" in terms
    assert "Consumer Arbitration Rules" in terms
    assert "small-claims" in terms
    assert "[EMAIL]" not in terms
    assert "[DATE]" not in terms
    assert "[CONTACT EMAIL]" not in terms
    assert "[AAA/JAMS]" not in terms
    assert "7 days" in terms
    assert "disposable" in terms.lower()
    assert "DRAFT" in terms and "DRAFT" in privacy
    assert "arbitration" in terms.lower()
    assert "not a statement of fact" in terms.lower()
    assert "attest" in terms.lower()
    assert "off until you turn it on" in terms.lower()
    assert "fresh opt-in" in terms.lower()
    assert "a notice alone does not" in terms.lower()
    assert "does not accept company messages" in terms.lower()
    assert "company-response form" not in terms.lower()
    assert "not shared or combined" in terms.lower()
    assert "don't sell" in privacy.lower() or "don't sell" in privacy.lower()
    assert "only jobs you logged" in privacy.lower()
    assert "correction form" not in privacy.lower()
    assert "company response" not in privacy.lower()
    assert "cannot turn it on" in privacy.lower()
    assert "does not combine" in privacy.lower()


def test_response_page_says_messages_are_not_published_and_documents_review():
    response = INTERFACE[INTERFACE.index("def _response"):INTERFACE.index("def _method")]
    assert "not posted" in response.lower() or "not shown" in response.lower() or "It is not posted" in response
    assert "pending review" in response.lower()
    assert "ADMIN_REVIEW.md" not in response
    assert "we may review" in response.lower()
    admin = (APP / "ADMIN_REVIEW.md").read_text(encoding="utf-8").lower()
    assert "not publish" in admin or "does not publish" in admin
    assert "pending_review" in admin
    assert "service-role key" in admin
