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
        assert "not mortgage" in lowered or "not a recommendation" in lowered
        assert "recommend" in lowered or "not a lender" in lowered
    assert "principal and interest" in RESULTS_DISCLAIMER.lower()
    assert "loan estimate" in RESULTS_DISCLAIMER.lower()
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
    assert "not a lender" in terms.lower()
    assert "not a recommendation to refinance" in terms.lower()
    assert "we don't sell" in privacy.lower()


def test_pdf_is_a_real_file_for_the_sample():
    pdf = build_report_pdf(analyze(make_sample()))
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


@pytest.fixture
def demo_env(monkeypatch):
    monkeypatch.setenv("REFINANCE_LOCAL_DEMO", "1")
    yield


def _app(query=None):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=60)
    for key, value in (query or {}).items():
        at.query_params[key] = value
    return at


def _all_markdown(at):
    return " ".join(m.value for m in at.markdown)


def test_app_landing_renders_with_disclaimer(demo_env):
    at = _app().run()
    assert not at.exception
    text = _all_markdown(at)
    assert "Refinance Break-Even" in text
    assert "not mortgage, tax, or legal advice" in text
    assert "not a lender" in text.lower()


def test_app_free_results_show_preview_and_paywall(demo_env):
    at = _app({"demo_sample": "1"}).run()
    assert not at.exception
    text = _all_markdown(at)
    assert "Free preview" in text
    assert "Full break-even report — one-time $19" in text
    assert "Month by month" not in text
    assert "$1,944.35" in text
    assert "$2,281.74" in text
    assert "$17,079.36" in text
    assert "1 year 6 months" in text
    assert "1 year 8 months" in text


def test_app_paid_results_show_the_schedule(demo_env):
    at = _app({"demo_sample": "1", "demo_user": "paid"}).run()
    assert not at.exception
    text = _all_markdown(at)
    assert "Month by month" in text
    assert "If the quoted rate were different" in text
    assert any("Download the report (PDF)" in b.label for b in at.download_button)
    assert any("Download schedule (CSV)" in b.label for b in at.download_button)


def test_app_missing_price_shows_setup_error(demo_env):
    at = _app({"demo_sample": "1", "demo_missing_price": "1"}).run()
    assert any("STRIPE_PRICE_ID_REFINANCE" in e.value for e in at.error)


def test_app_terms_page(demo_env):
    at = _app({"view": "terms"}).run()
    assert not at.exception
    assert "Terms of Service" in _all_markdown(at)


def test_demo_refuses_live_keys():
    from demo import demo_active

    os.environ["REFINANCE_LOCAL_DEMO"] = "1"
    try:
        assert demo_active("sk_live_x") is False
        assert demo_active("sk_test_x") is True
    finally:
        del os.environ["REFINANCE_LOCAL_DEMO"]


def test_app_entry_requires_a_balance(demo_env):
    at = _app().run()
    at.sidebar.radio[0].set_value("Run the numbers").run()
    next(b for b in at.button if b.label == "See my break-even preview").click().run()
    assert any("balance" in e.value.lower() for e in at.error)
