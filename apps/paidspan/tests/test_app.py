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


def test_my_company_scores_use_only_the_signed_in_notary(demo_env):
    at = _app({"view": "lookup", "company": "Northstar Closing Desk"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "My company scores" in text
    assert "Based only on your own logged jobs." in text
    assert "Average days to payment (paid jobs only) 18" in text
    assert "Jobs in this score 2" in text
    assert "Paid within 30 days 100%" in text
    assert "Still unpaid after 90 days 0%" in text
    assert "10-24" not in text
    assert "80%" not in text
    assert "user-reported, not verified" in text
    assert "not a statement of fact about any company" in text
    assert "not combined" in text
    assert "demo-notary-" not in text
    assert "Cedar Route Signings" not in text


def test_a_company_only_other_notaries_logged_has_no_personal_score(demo_env):
    at = _app({"view": "lookup", "company": "Cedar Route Signings"}).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "You have no logged jobs for this company." in text
    assert "Average days to payment (paid jobs only)" not in text
    assert "user-reported, not verified" in text


def test_pooling_and_company_response_are_hidden(demo_env):
    at = _app({"view": "pooling"}).run()
    assert not at.exception, at.exception
    menu = next(item for item in at.radio if item.label == "Menu")
    assert "Pooling" not in menu.options
    assert "Company response" not in menu.options
    assert "My company scores" in menu.options
    text = _text(at)
    assert "Include my jobs" not in text
    assert "Submit for review" not in text
    hidden = _app({"view": "response"}).run()
    assert "Submit for review" not in [button.label for button in hidden.button]
    assert not hidden.text_area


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


def test_a_hidden_response_form_cannot_place_a_message_on_a_score(demo_env):
    at = _app({"view": "response"}).run()
    assert not at.exception, at.exception
    assert "Submit for review" not in [button.label for button in at.button]
    looked = _app({"view": "lookup", "company": "Northstar Closing Desk"}).run()
    lookup = _text(looked)
    assert "Please look at the jobs from August." not in lookup
    assert "ops@example.com" not in lookup
    assert "Based only on your own logged jobs." in lookup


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
    assert "Log in to see scores from your own jobs." in text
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
