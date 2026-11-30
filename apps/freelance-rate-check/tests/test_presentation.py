"""Disclaimers, copy rules, and a local-demo smoke run. No Stripe and no Supabase."""

import os
from pathlib import Path

import pytest

import copy_text
from copy_text import (
    AVOID_WORDS,
    CHECKOUT_DISCLAIMER,
    LANDING_STRIP,
    RESULTS_DISCLAIMER,
    SHORT_DISCLAIMER,
    privacy_markdown,
    terms_markdown,
)
from engine import analyze, make_sample
from report import build_report_pdf

APP_DIR = Path(__file__).resolve().parents[1]
INTERFACE = (APP_DIR / "interface.py").read_text(encoding="utf-8")


def test_disclaimers_say_the_key_things():
    for text in (LANDING_STRIP, SHORT_DISCLAIMER, RESULTS_DISCLAIMER):
        lowered = text.lower()
        assert "not tax" in lowered or "not a tax return" in lowered
        assert "not a tax return" in lowered or "not a recommendation" in lowered
    assert "not a tax return" in RESULTS_DISCLAIMER.lower()
    assert "92.35%" in RESULTS_DISCLAIMER
    assert "no subscription" in CHECKOUT_DISCLAIMER.lower()
    assert "guarantee" in CHECKOUT_DISCLAIMER.lower()


def test_footer_and_results_screens_render_disclaimers():
    footer = INTERFACE[INTERFACE.index("def _footer"):INTERFACE.index("def _rules")]
    assert "SHORT_DISCLAIMER" in footer
    results = INTERFACE[INTERFACE.index("def _results"):INTERFACE.index("def _paid_report")]
    assert "_full_disclaimer()" in results
    fuller = INTERFACE[INTERFACE.index("def _full_disclaimer"):INTERFACE.index("def _sidebar")]
    assert "RESULTS_DISCLAIMER" in fuller
    assert "CHECKOUT_DISCLAIMER" in INTERFACE[INTERFACE.index("def _checkout_panel"):INTERFACE.index("def _results")]
    run = INTERFACE[INTERFACE.index("def run("):]
    assert run.rstrip().endswith("_footer()")


def test_marketing_copy_avoids_risky_claims():
    marketing = " ".join(
        [copy_text.HEADLINE, copy_text.TAGLINE, copy_text.ALT_TAGLINE, *copy_text.BULLETS, copy_text.CTA]
    ).lower()
    for word in AVOID_WORDS:
        assert word not in marketing


def test_legal_drafts_keep_placeholders_visible():
    terms = terms_markdown()
    privacy = privacy_markdown()
    assert "[LEGAL ENTITY NAME, LLC]" in terms and "[LEGAL ENTITY NAME, LLC]" in privacy
    assert "DRAFT" in terms and "DRAFT" in privacy
    assert "arbitration" in terms.lower()
    assert "not a tax return" in terms.lower()
    assert "not a recommendation to leave a job" in terms.lower()
    assert "we don't sell" in privacy.lower()


def test_pdf_is_a_real_file_for_the_sample():
    pdf = build_report_pdf(analyze(make_sample()))
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


@pytest.fixture
def demo_env(monkeypatch):
    monkeypatch.setenv("FREELANCE_RATE_LOCAL_DEMO", "1")
    yield


def _app(query=None):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=90)
    for key, value in (query or {}).items():
        at.query_params[key] = value
    return at


def _all_markdown(at):
    return " ".join(m.value for m in at.markdown)


def test_app_landing_renders_with_disclaimer(demo_env):
    at = _app().run()
    assert not at.exception
    text = _all_markdown(at)
    assert "Freelance Rate Check" in text
    assert "not tax, legal, or employment advice" in text
    assert "not a tax return" in text.lower()


def test_app_free_results_show_preview_and_paywall(demo_env):
    at = _app({"demo_sample": "1"}).run()
    assert not at.exception
    text = _all_markdown(at)
    assert "Free preview" in text
    assert "Full rate report — one-time $15" in text
    assert "Where the rate goes" not in text
    assert "$103.88" in text
    assert "$59,115.00" in text
    assert "$40,825.01" in text
    assert "$18,289.99" in text


def test_app_paid_results_show_the_split(demo_env):
    at = _app({"demo_sample": "1", "demo_user": "paid"}).run()
    assert not at.exception
    text = _all_markdown(at)
    assert "Where the rate goes" in text
    assert "If the hours or the percent change" in text
    assert "$2,603.40" in text
    assert any("Download the report (PDF)" in b.label for b in at.download_button)
    assert any("Download the worksheet (CSV)" in b.label for b in at.download_button)


def test_app_missing_price_shows_setup_error(demo_env):
    at = _app({"demo_sample": "1", "demo_missing_price": "1"}).run()
    assert any("STRIPE_PRICE_ID_FREELANCE" in e.value for e in at.error)


def test_app_terms_page(demo_env):
    at = _app({"view": "terms"}).run()
    assert not at.exception
    assert "Terms of Service" in _all_markdown(at)


def test_demo_refuses_live_keys():
    from demo import demo_active

    os.environ["FREELANCE_RATE_LOCAL_DEMO"] = "1"
    try:
        assert demo_active("sk_live_x") is False
        assert demo_active("sk_test_x") is True
    finally:
        del os.environ["FREELANCE_RATE_LOCAL_DEMO"]


def test_app_entry_requires_a_salary(demo_env):
    at = _app().run()
    at.sidebar.radio[0].set_value("Run the numbers").run()
    next(b for b in at.button if b.label == "See my rate preview").click().run()
    assert any("salary" in e.value.lower() for e in at.error)
