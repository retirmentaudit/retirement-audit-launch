"""Gateway retries for Supabase. These tests do not call the network."""

from pathlib import Path

import pytest

from supabase_retry import (
    FRIENDLY_UNAVAILABLE,
    RetryingSupabase,
    TransientDatabaseError,
    call_with_retry,
    user_facing_error,
)


class GatewayError(Exception):
    def __init__(self, status):
        super().__init__(f"Request failed with status {status}")
        self.status = status


def test_one_526_then_success_is_silent():
    sleeps = []
    calls = {"n": 0}

    def operation():
        calls["n"] += 1
        if calls["n"] == 1:
            raise GatewayError(526)
        return {"id": "purchase-1"}

    result = call_with_retry(operation, sleep=sleeps.append)
    assert result == {"id": "purchase-1"}
    assert calls["n"] == 2
    assert sleeps == [0.5]
    assert "<html" not in str(result)


def test_three_526s_show_a_friendly_message_and_no_html():
    sleeps = []
    html = "<html><head><title>526</title></head><body>cloudflare</body></html>"

    def operation():
        raise RuntimeError(f"Request failed with status 526 {html}")

    with pytest.raises(TransientDatabaseError) as caught:
        call_with_retry(operation, sleep=sleeps.append)
    shown = user_facing_error(caught.value)
    assert shown == FRIENDLY_UNAVAILABLE
    assert "<html" not in shown
    assert "cloudflare" not in shown.lower()
    assert sleeps == [0.5, 1.0]


def test_4xx_and_auth_failures_are_not_retried():
    sleeps = []
    calls = {"n": 0}

    def denied():
        calls["n"] += 1
        raise RuntimeError("401 Unauthorized")

    with pytest.raises(RuntimeError, match="401"):
        call_with_retry(denied, sleep=sleeps.append)
    assert calls["n"] == 1
    assert sleeps == []

    def bad_request():
        raise RuntimeError("400 invalid session")

    with pytest.raises(RuntimeError, match="400 invalid session"):
        call_with_retry(bad_request, sleep=sleeps.append)


def test_html_without_a_status_is_hidden_and_not_retried():
    sleeps = []

    def operation():
        raise RuntimeError("<html><body>bad gateway page</body></html>")

    with pytest.raises(TransientDatabaseError) as caught:
        call_with_retry(operation, sleep=sleeps.append)
    assert user_facing_error(caught.value) == FRIENDLY_UNAVAILABLE
    assert sleeps == []


class _Query:
    def __init__(self, fail_times):
        self.fail_times = fail_times
        self.calls = 0

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def execute(self):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise GatewayError(526)
        return {"data": [{"user_id": "a"}]}


class _Auth:
    def __init__(self):
        self.calls = 0

    def sign_in_with_password(self, _credentials):
        self.calls += 1
        if self.calls == 1:
            raise GatewayError(526)
        return {"user": "ok"}


class _Client:
    def __init__(self, fail_times=0):
        self.query = _Query(fail_times)
        self.auth_api = _Auth()

    def table(self, _name):
        return self.query

    def rpc(self, _fn, _params=None):
        return self.query

    @property
    def auth(self):
        return self.auth_api


def test_checkout_links_open_outside_the_host_frame():
    root = Path(__file__).resolve().parents[1]
    loan = (root / "apps" / "loan-plan-audit" / "checkout.py").read_text(encoding="utf-8")
    link_fn = loan[loan.index("def stripe_pay_link"):loan.index("def normalize_guest_email")]
    assert 'target="_blank"' in link_fn
    assert 'target="_top"' not in link_fn
    dealer = (root / "apps" / "dealer-fee-audit" / "interface.py").read_text(encoding="utf-8")
    panel = dealer[dealer.index("def _checkout_panel"):dealer.index("def _results")]
    assert "st.link_button" in panel
    retirement = (root / "app.py").read_text(encoding="utf-8")
    checkout = retirement[retirement.index("def render_checkout_link"):retirement.index("def render_unlock_paywall")]
    assert "st.link_button" in checkout


def test_stripe_checkout_is_not_retried_by_the_supabase_helper():
    source = (Path(__file__).resolve().parents[1] / "supabase_retry.py").read_text(encoding="utf-8")
    assert "import stripe" not in source
    assert "Session.create" not in source
    loan = (Path(__file__).resolve().parents[1] / "apps" / "loan-plan-audit" / "interface.py").read_text(encoding="utf-8")
    create = loan[loan.index("ctx.stripe.checkout.Session.create"):loan.index("ctx.stripe.checkout.Session.create") + 80]
    assert "call_with_retry" not in create


def test_shared_client_retries_rpc_and_login_but_not_a_401():
    client = RetryingSupabase(_Client(fail_times=1), sleep=lambda _seconds: None)
    assert client.rpc("prepare_loan_guest_purchase", {}).execute()["data"][0]["user_id"] == "a"
    assert client.table("user_profiles").select("*").eq("user_id", "a").execute()["data"]
    signed_in = client.auth.sign_in_with_password({"email": "a@example.com", "password": "nope"})
    assert signed_in == {"user": "ok"}
    assert client._client.auth_api.calls == 2

    class DeniedAuth:
        def sign_in_with_password(self, _credentials):
            raise RuntimeError("403 Forbidden")

    class DeniedClient(_Client):
        @property
        def auth(self):
            return DeniedAuth()

    with pytest.raises(RuntimeError, match="403"):
        RetryingSupabase(DeniedClient(), sleep=lambda _seconds: None).auth.sign_in_with_password({})
