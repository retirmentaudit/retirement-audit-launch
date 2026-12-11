"""Copy, share card, PDF, and sample posts. No network."""

import ast
import os
from pathlib import Path

import pytest

from copy_text import (
    CHECKOUT_DISCLAIMER,
    INPUT_LABELS,
    LANDING_STRIP,
    RESULTS_DISCLAIMER,
    RULES_CHECKED_LINE,
    SHORT_DISCLAIMER,
    privacy_markdown,
    terms_markdown,
)
from engine import make_scenario, build_audit
from pdf_report import build_report_pdf, report_sections
from share_card import card_lines, render_share_card
from carousels import all_decks, render_slide
from PIL import Image
import io

ROOT = Path(__file__).resolve().parents[1]
BANNED = (
    "best plan for you",
    "you should",
    "we recommend",
    "debt relief",
    "erase your",
    "cancel your loans",
    "official",
    "federal program",
    "guaranteed",
    "you qualify",
    "advisor",
    "counselor",
    "consultant",
    "act now",
    "expert",
)


def test_disclaimers_match_the_legal_text_and_placeholders_stay():
    assert SHORT_DISCLAIMER.startswith("Educational estimates only — not financial, legal, or tax advice.")
    assert "Not affiliated with the U.S. Department of Education or any loan servicer." in SHORT_DISCLAIMER
    assert "You never have to pay for help with federal student loans." in SHORT_DISCLAIMER
    assert "November 26, 2026" in RESULTS_DISCLAIMER
    assert "we don't recommend any plan" in RESULTS_DISCLAIMER
    assert CHECKOUT_DISCLAIMER.startswith("You're buying access to a software report.")
    assert "One-time charge of $1.99." in CHECKOUT_DISCLAIMER
    assert "Not affiliated with the U.S. Department of Education." in LANDING_STRIP
    terms = terms_markdown()
    privacy = privacy_markdown()
    for token in ("[DATE]", "[LEGAL ENTITY NAME, LLC]", "[ADDRESS]", "[CONTACT EMAIL]", "[EMAIL]", "[STATE]", "[AAA/JAMS]"):
        assert token in terms
    for token in ("[DATE]", "[LEGAL ENTITY NAME, LLC]", "[CONTACT EMAIL]", "[PROVIDER]", "[AI provider]", "[EMAIL]", "[ADDRESS]"):
        assert token in privacy
    assert "[No advertising pixels on the app.]" in privacy


def test_share_card_hides_balances_and_income_by_default():
    audit = build_audit(make_scenario())
    plans = audit.worlds["primary"]
    hidden = "\n".join(card_lines(audit, plans, show_private=False))
    shown = "\n".join(card_lines(audit, plans, show_private=True))
    assert "40,000" not in hidden
    assert "53,000" not in hidden
    assert "Balance" not in hidden
    assert "Income" not in hidden
    assert "40,000" in shown
    assert "53,000" in shown
    assert "221" in hidden
    assert "https://loanplanaudit.streamlit.app" in hidden
    assert "Estimate. Not advice." in hidden
    assert SHORT_DISCLAIMER in hidden
    image = Image.open(io.BytesIO(render_share_card(audit, plans, show_private=False)))
    assert image.size == (1080, 1350)


def test_pdf_includes_the_method_and_disclaimers():
    audit = build_audit(make_scenario())
    plans = audit.worlds["primary"]
    sections = "\n".join(report_sections(audit, plans, generated_on="2026-11-27"))
    assert RESULTS_DISCLAIMER in sections
    assert SHORT_DISCLAIMER in sections
    assert "How we calculated" in sections
    assert "studentaid.gov" in sections
    pdf = build_report_pdf(audit, plans, generated_on="2026-11-27")
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_sample_posts_end_on_the_disclaimer_and_cite_studentaid():
    decks = all_decks()
    assert len(decks) == 5
    assert [len(slides) for _name, slides in decks] == [6, 5, 5, 5, 5]
    for _name, slides in decks:
        text = "\n".join(slide.title + "\n" + slide.body for slide in slides)
        assert "studentaid.gov" in text.lower()
        assert slides[-1].kicker == "disclaimer"
        assert "Educational estimates only" in slides[-1].body
        assert "https://loanplanaudit.streamlit.app" in slides[-1].body
        assert render_slide(slides[-1]).size == (1080, 1350)
    salary = dict(decks)["same-salary-three-plans"]
    assert "Hypothetical example" in salary[0].body


def test_save_is_not_offered_and_the_footer_names_the_check_date():
    assert RULES_CHECKED_LINE == "Rules last checked: Nov 2026"
    interface = (ROOT / "interface.py").read_text(encoding="utf-8")
    copy = (ROOT / "copy_text.py").read_text(encoding="utf-8")
    assert "Currently on SAVE?" not in interface
    assert "Currently on SAVE?" not in copy
    assert "SAVE checklist" not in interface
    assert RULES_CHECKED_LINE in copy
    footer = interface[interface.index("def _footer"):interface.index("def _rules")]
    assert "RULES_CHECKED_LINE" in footer
    assert "First disbursement date" in interface
    assert "SAVE ended in March 2026" in copy
    assert "enroll in the SAVE" not in copy.lower()
    assert "enroll in save" not in interface.lower()


def test_conversion_copy_is_plain_and_does_not_promise_an_outcome():
    from copy_text import (
        BULLETS,
        CHECKOUT_BUTTON,
        CTA,
        FREE_ESTIMATE_NOTE,
        LANDING_HEADLINE,
        OFFER_PRICE,
        PRIVACY_LINE,
        QUIET_LINE,
        WHO_FOR,
    )

    interface = (ROOT / "interface.py").read_text(encoding="utf-8")
    assert LANDING_HEADLINE == "See the lowest estimated payment after the 2026 changes"
    assert "federal student loans" in WHO_FOR
    assert len(BULLETS) == 3
    assert "free estimate" in BULLETS[0]
    assert "$1.99" in BULLETS[2]
    assert "The estimate is free." in FREE_ESTIMATE_NOTE
    assert "one-time $1.99" in FREE_ESTIMATE_NOTE
    assert CTA == "See my free estimate"
    assert CHECKOUT_BUTTON == "Get the full report for $1.99"
    assert "7-day refund" in OFFER_PRICE
    assert "$1.99" in OFFER_PRICE
    assert "Social Security number" in PRIVACY_LINE
    assert "Step {step} of 3" not in interface
    assert "CTA" in interface
    assert "CHECKOUT_BUTTON" in interface
    landing = interface[interface.index("def _landing"):interface.index("def _empty_amount")]
    assert "WHO_FOR" in landing
    assert "BULLETS" in landing
    assert "FREE_ESTIMATE_NOTE" in landing
    assert "quiet-line" not in landing
    footer = interface[interface.index("def _footer"):interface.index("def _rules")]
    assert "QUIET_LINE" in footer
    assert "quiet-footer" in footer
    assert QUIET_LINE.startswith("Educational estimates only")
    form = interface[interface.index("def _short_form"):interface.index("def _show_teaser")]
    assert 'placeholder="e.g. 40000"' in form
    assert 'placeholder="e.g. 53000"' in form
    assert "Example rate: 6.5%" in form
    assert "_scenario_errors" in form
    joined = " ".join(
        (LANDING_HEADLINE, WHO_FOR, *BULLETS, FREE_ESTIMATE_NOTE, CTA, CHECKOUT_BUTTON, OFFER_PRICE, PRIVACY_LINE)
    ).lower()
    for phrase in ("debt relief", "forgiveness guaranteed", "act now", "only a few", "spots left", "guaranteed"):
        assert phrase not in joined


def test_sample_posts_are_not_on_the_public_menu():
    from interface import NAV_ITEMS, SAMPLE_POSTS_PAGE, _nav_items, Ctx

    assert SAMPLE_POSTS_PAGE not in NAV_ITEMS
    public = Ctx(
        supabase=None,
        stripe=None,
        price_id="price_loan",
        app_url="https://loanplanaudit.streamlit.app",
        local_sandbox=False,
        openai_client=None,
    )
    local = Ctx(
        supabase=None,
        stripe=None,
        price_id="price_loan",
        app_url="https://loanplanaudit.streamlit.app",
        local_sandbox=True,
        openai_client=None,
    )
    assert SAMPLE_POSTS_PAGE not in _nav_items(public)
    assert SAMPLE_POSTS_PAGE in _nav_items(local)
    interface = (ROOT / "interface.py").read_text(encoding="utf-8")
    assert 'page == SAMPLE_POSTS_PAGE and ctx.local_sandbox' in interface


def test_inputs_do_not_ask_for_credentials_and_source_stays_clean():
    labels = " ".join(INPUT_LABELS).lower()
    assert "social security" not in labels
    assert "fsa" not in labels
    assert "servicer" not in labels
    source = ""
    for path in ROOT.rglob("*.py"):
        if "tests" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        source += text
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                lowered = node.value.lower()
                for phrase in BANNED:
                    assert phrase not in lowered, f"{phrase} in {path.name}: {node.value[:80]}"
    assert "Product.create" not in source
    assert "Price.create" not in source
    assert "Subscription.create" not in source
    assert "fbq(" not in source
    assert "googletagmanager" not in source
    assert "facebook.com/tr" not in source


def _markdown(at) -> str:
    return " ".join(block.value for block in at.markdown)


def _labeled(widgets, label):
    return next(widget for widget in widgets if widget.label == label)


@pytest.fixture
def demo_env(monkeypatch):
    monkeypatch.setenv("LOAN_PLAN_AUDIT_LOCAL_DEMO", "1")
    yield


def _demo_app(query=None):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40)
    for key, value in (query or {}).items():
        at.query_params[key] = value
    return at


def test_landing_explains_the_free_estimate_and_does_not_invent_numbers(demo_env):
    from copy_text import BULLETS, CTA, FREE_ESTIMATE_NOTE, QUIET_LINE, WHO_FOR

    at = _demo_app().run()
    assert not at.exception
    text = _markdown(at)
    assert WHO_FOR in text
    for bullet in BULLETS:
        assert bullet in text
    assert FREE_ESTIMATE_NOTE in text
    assert f"class='quiet-footer'>{QUIET_LINE}" in text
    assert f"class='quiet-line'>{QUIET_LINE}" not in text
    balance = _labeled(at.number_input, "Total federal loan balance")
    income = _labeled(at.number_input, "Annual income")
    rate = _labeled(at.number_input, "Average interest rate (%)")
    assert balance.value is None
    assert income.value is None
    assert rate.value == 6.5
    assert "Sample posts" in list(at.sidebar.radio[0].options)
    _labeled(at.button, CTA).click().run()
    assert not at.exception
    errors = " ".join(error.value for error in at.error)
    assert "Enter your total federal loan balance." in errors
    assert "Enter your annual income." in errors
    assert "Your estimate" not in _markdown(at)


def test_entered_zero_income_is_a_real_estimate_and_a_blank_is_not(demo_env):
    from copy_text import CTA

    at = _demo_app().run()
    _labeled(at.number_input, "Total federal loan balance").set_value(40000.0).run()
    _labeled(at.selectbox, "State of residence").set_value("TX").run()
    _labeled(at.button, CTA).click().run()
    assert "Enter your annual income." in " ".join(error.value for error in at.error)
    assert "Your estimate" not in _markdown(at)
    _labeled(at.number_input, "Annual income").set_value(0.0).run()
    _labeled(at.button, CTA).click().run()
    assert not at.exception
    assert "Enter your annual income." not in " ".join(error.value for error in at.error)
    assert "Your estimate" in _markdown(at)


def test_sample_numbers_show_the_free_estimate(demo_env):
    from copy_text import CTA

    at = _demo_app().run()
    _labeled(at.number_input, "Total federal loan balance").set_value(40000.0).run()
    _labeled(at.number_input, "Annual income").set_value(53000.0).run()
    _labeled(at.selectbox, "State of residence").set_value("TX").run()
    _labeled(at.button, CTA).click().run()
    assert not at.exception
    text = _markdown(at)
    assert "Your estimate" in text
    assert "221" in text


def test_public_menu_ignores_the_sample_posts_page():
    from streamlit.testing.v1 import AppTest

    def _public():
        from interface import Ctx, run

        run(
            Ctx(
                supabase=None,
                stripe=None,
                price_id="price_loan",
                app_url="https://loanplanaudit.streamlit.app",
                local_sandbox=False,
                openai_client=None,
                unlock_token="local-demo-unlock-token",
            )
        )

    at = AppTest.from_function(_public, default_timeout=40)
    at.query_params["page"] = "Sample posts"
    at.run()
    assert not at.exception
    assert "Sample posts" not in list(at.sidebar.radio[0].options)
    assert at.session_state["nav"] == "Home"
    captions = " ".join(block.value for block in at.caption)
    assert "Hypothetical drafts" not in captions
    assert "Hypothetical drafts" not in _markdown(at)


def test_local_demo_can_still_open_sample_posts(demo_env):
    at = _demo_app({"view": "posts"}).run()
    assert not at.exception
    captions = " ".join(block.value for block in at.caption)
    assert "Hypothetical drafts" in captions
    assert at.session_state["nav"] == "Sample posts"
    assert "Sample posts" in list(at.sidebar.radio[0].options)


def test_demo_refuses_live_keys():
    from demo import demo_active

    os.environ["LOAN_PLAN_AUDIT_LOCAL_DEMO"] = "1"
    try:
        assert demo_active("sk_live_x") is False
        assert demo_active("sk_test_x") is True
    finally:
        os.environ.pop("LOAN_PLAN_AUDIT_LOCAL_DEMO", None)
