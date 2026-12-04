"""Smoke run of the Streamlit app in local demo mode."""

import os
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def demo_env(monkeypatch):
    monkeypatch.setenv("PAIDSPAN_LOCAL_DEMO", "1")
    yield


def _app(query=None):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=60)
    for key, value in (query or {}).items():
        at.query_params[key] = value
    return at


def _text(at) -> str:
    parts = [block.value for block in at.markdown]
    parts += [block.value for block in at.caption]
    parts += [block.value for block in at.info]
    if hasattr(at, "warning"):
        parts += [block.value for block in at.warning]
    parts += [block.value for block in at.success]
    if hasattr(at, "metric"):
        parts += [f"{block.label} {block.value}" for block in at.metric]
    if hasattr(at, "subheader"):
        parts += [block.value for block in at.subheader]
    if hasattr(at, "dataframe"):
        parts += [str(frame.value) for frame in at.dataframe]
    if hasattr(at, "checkbox"):
        parts += [box.label for box in at.checkbox]
    return "\n".join(parts)


def test_home_renders_the_disclaimer_and_a_disabled_plan(demo_env):
    at = _app({"view": "home"}).run()
    assert not at.exception
    text = _text(at)
    assert "Paidspan (working name)" in text
    assert "not a statement of fact" in text.lower()
    assert "not legal" in text.lower()
    plan = next(button for button in at.button if button.label.startswith("Annual plan"))
    assert plan.disabled is True
    assert any("No payment is collected" in block.value for block in at.caption)


def test_personal_log_shows_own_stats_and_not_other_notaries(demo_env):
    at = _app({"view": "jobs"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Outstanding in your log $270.00" in text
    assert "Northstar Closing Desk" in text
    assert "Your average days" in text or "Your average days to payment" in text
    assert "demo-notary-" not in text
    assert "I attest that this entry is accurate and from my own signing job." in text
    assert "There is no comment field." in text


def test_lookup_with_enough_data_shows_rounded_figures_and_the_disclaimer(demo_env):
    at = _app({"view": "lookup", "company": "Northstar Closing Desk"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Average days to payment (paid jobs only) 20" in text
    assert "Paid jobs in this average 5-9" in text
    assert "Paid within 30 days 80%" in text
    assert "Still unpaid after 90 days 10%" in text
    assert "Logged jobs in this figure: 10-24" in text
    assert "user-reported, not verified" in text
    assert "not a statement of fact about any company" in text
    assert "Not enough data yet" not in text
    assert "demo-notary-" not in text


def test_lookup_below_the_threshold_hides_figures(demo_env):
    at = _app({"view": "lookup", "company": "Birch Lane Signings"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Not enough data yet" in text
    assert "Average days to payment (paid jobs only)" not in text
    assert "65%" not in text
    assert "user-reported, not verified" in text


def test_pooling_is_off_until_the_notary_turns_it_on(demo_env):
    at = _app({"view": "pooling"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Pooling is off." in text
    assert "off by default" in text
    box = next(item for item in at.checkbox if "Include my jobs" in item.label)
    assert box.value is False


def test_company_response_form_is_present_and_not_a_public_board(demo_env):
    at = _app({"view": "response"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Company response" in text
    assert "not posted on the lookup" in text
    assert any(area.label == "Message" for area in at.text_area)
    assert any(box.label == "Contact email" for box in at.text_input)
    labels = [button.label for button in at.button]
    assert "Submit for review" in labels


def test_terms_page_names_south_carolina_and_york_county(demo_env):
    at = _app({"view": "terms"}).run()
    assert not at.exception
    text = _text(at)
    assert "Terms of Service" in text
    assert "South Carolina" in text
    assert "York County" in text
    assert "[GOVERNING STATE]" not in text
    assert "[LEGAL ENTITY NAME, LLC]" in text
    assert "[BUSINESS ADDRESS]" in text
    assert "retirementaudit@gmail.com" in text
    assert "December 3, 2026" in text
    assert "Consumer Arbitration Rules" in text
    assert "[EMAIL]" not in text
    assert "[DATE]" not in text
    privacy = _app({"view": "privacy"}).run()
    assert not privacy.exception
    privacy_text = _text(privacy)
    assert "South Carolina" in privacy_text
    assert "York County, South Carolina" in privacy_text
    assert "[GOVERNING STATE]" not in privacy_text
    assert "[LEGAL ENTITY NAME, LLC]" in privacy_text
    assert "[BUSINESS ADDRESS]" in privacy_text


def test_a_response_is_saved_for_review_and_not_shown_as_a_figure(demo_env):
    at = _app({"view": "response"}).run()
    next(box for box in at.text_input if box.label == "Company name").set_value("Northstar Closing Desk")
    next(box for box in at.text_input if box.label == "Contact email").set_value("ops@example.com")
    at.text_area[0].set_value("Please look at the jobs from August.")
    next(button for button in at.button if button.label == "Submit for review").click().run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Saved for review" in text
    assert "not shown on the company lookup" in text
    looked = _app({"view": "lookup", "company": "Northstar Closing Desk"}).run()
    lookup = _text(looked)
    assert "Please look at the jobs from August." not in lookup
    assert "ops@example.com" not in lookup


def test_add_job_requires_the_attestation(demo_env):
    at = _app({"view": "jobs"}).run()
    next(box for box in at.text_input if box.label == "Company").set_value("Cedar Route Signings")
    next(button for button in at.button if button.label == "Add job").click().run()
    assert any("accurate" in error.value for error in at.error)
    assert "Cedar Route Signings" not in _text(at)


def test_signup_explains_email_confirmation(demo_env):
    at = _app({"view": "jobs", "demo_login": "0"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "I agree to the Terms of Service and Privacy Policy, and I confirm I am 18 or older." in text
    assert "confirmation link" in text
    assert "until that email is confirmed" in text


def test_unconfirmed_email_cannot_see_figures_or_log_jobs(demo_env):
    at = _app({"view": "lookup", "company": "Northstar Closing Desk", "demo_unconfirmed": "1"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Confirm your email" in text
    assert "Average days to payment (paid jobs only)" not in text
    jobs = _app({"view": "jobs", "demo_unconfirmed": "1"}).run()
    assert "Confirm your email" in _text(jobs)
    assert not any(button.label == "Add job" for button in jobs.button)


def test_lookup_requires_sign_in(demo_env):
    at = _app({"view": "lookup", "company": "Northstar Closing Desk", "demo_login": "0"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "Log in to look up a company." in text
    assert "Average days to payment (paid jobs only)" not in text
    assert any(box.label.startswith("I agree to the Terms") for box in at.checkbox)


def test_demo_refuses_live_keys():
    from demo import demo_active

    os.environ["PAIDSPAN_LOCAL_DEMO"] = "1"
    try:
        assert demo_active("sk_live_x") is False
        assert demo_active("sk_test_x") is True
        assert demo_active(None) is True
    finally:
        del os.environ["PAIDSPAN_LOCAL_DEMO"]
