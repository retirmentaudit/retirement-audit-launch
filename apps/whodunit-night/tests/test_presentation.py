"""Legal pages, the PDF, and the adults-only copy."""

from pathlib import Path

from checkout import PRICE_LABEL
from copy_text import AI_LABEL, CONTENT_WARNING, FICTION_DISCLAIMER, REFUND_TERMS, privacy_markdown, terms_markdown
from generate import generate_kit
from model import AGE_RANGES
from parties import sample_party
from pdf_kit import build_pdf, document_lines

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[1]


def test_age_ranges_start_at_18_and_there_is_no_family_or_office_mode():
    for band in AGE_RANGES:
        start = int(band.replace("+", "").split("-")[0])
        assert start >= 18
    source = "\n".join(path.read_text(encoding="utf-8") for path in (APP / "model.py", APP / "interface.py", APP / "copy_text.py"))
    assert "13-17" not in source
    assert "Family & Friends" not in source
    assert "workplace edition" not in source.lower() or "no workplace" in source.lower() or "There's no" in source or "no office" in source.lower()


def test_legal_pages_name_the_real_contact_and_have_no_placeholders():
    terms = terms_markdown()
    privacy = privacy_markdown()
    for text in (terms, privacy):
        assert "retirementaudit@gmail.com" in text
        for token in ("[DATE]", "[LEGAL", "[CONTACT", "[EMAIL]", "[STATE]", "[ADDRESS]", "[PROVIDER]", "[AI provider]", "[AAA"):
            assert token not in text
    assert "responsible for what you type" in terms
    assert "guests' consent" in terms
    assert "Read the kit before" in terms
    assert "do not promise you an exclusive copyright" in terms.lower()
    assert "greater of the amount you paid us in the 12 months before the claim or $50" in terms
    assert "Federal Arbitration Act" in terms
    assert "$1.99" in terms
    assert "regenerate it free" in terms.lower()
    for name in ("Supabase", "Stripe", "OpenAI"):
        assert name in privacy
    assert "do not sell personal information" in privacy.lower()
    assert "30 days" in privacy
    assert "store set to false" in privacy or "store to false" in privacy
    assert PRICE_LABEL == "1.99"
    assert PRICE_LABEL in REFUND_TERMS
    assert FICTION_DISCLAIMER.endswith("any resemblance is for laughs.")
    assert AI_LABEL == "AI-assisted."
    assert "18" in CONTENT_WARNING
    assert "cheeky innuendo" in CONTENT_WARNING
    assert "does not include explicit" in CONTENT_WARNING
    assert "does not block joke topics" not in CONTENT_WARNING


def test_pdf_is_a_real_file_and_each_character_booklet_is_one_page():
    party, seed = sample_party("adult")
    kit = generate_kit(party, seed)
    blob = build_pdf(kit)
    assert blob.startswith(b"%PDF-")
    assert len(blob) > 20_000
    text = "\n".join(document_lines(kit))
    assert FICTION_DISCLAIMER in text
    assert AI_LABEL in text
    for guest in party.guests:
        assert guest.age_range not in text
    booklets = [mark for mark in build_pdf.last_marks if mark[0].startswith("booklet:")]
    assert len(booklets) == len(kit.sheets)
    assert all(start == end for _label, start, end in booklets)


def test_app_does_not_create_stripe_products_or_claim_a_public_url():
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (APP / "app.py", APP / "checkout.py", APP / "interface.py", APP / "README.md")
        if path.exists() or path.name != "README.md"
    )
    readme = (APP / "README.md").read_text(encoding="utf-8") if (APP / "README.md").exists() else ""
    blob = source + readme
    assert "Product.create" not in blob
    assert "Price.create" not in blob
    assert "streamlit.app" not in blob
    app_source = (APP / "app.py").read_text(encoding="utf-8")
    demo_source = (APP / "demo.py").read_text(encoding="utf-8")
    assert "WHODUNIT_STRIPE_SECRET_KEY" in app_source
    assert "WHODUNIT_STRIPE_PRICE_ID" in app_source
    assert 'read_secret(_secrets, "STRIPE_SECRET_KEY")' not in app_source
    assert '"STRIPE_SECRET_KEY"' not in app_source
    assert '"STRIPE_SECRET_KEY"' not in demo_source
    assert "STRIPE_PRICE_ID_WHODUNIT" not in app_source
    app_source = (APP / "app.py").read_text(encoding="utf-8")
    assert 'page_title="Whodunit Night"' in app_source
    assert "whodunit_night" in (ROOT / "supabase" / "migrations" / "20261201_whodunit_night.sql").read_text()
