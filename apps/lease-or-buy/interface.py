"""Streamlit screens for Lease or Buy Check."""

from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from checkout import (
    PRICE_SETUP_ERROR,
    PRODUCT,
    UNLOCK_TOKEN_SETUP_ERROR,
    checkout_block_reason,
    commit_unlock,
    fulfillment_decision,
    onetime_checkout_params,
)
from copy_text import (
    ALT_TAGLINE,
    BULLETS,
    CHECKOUT_BUTTON,
    CHECKOUT_DISCLAIMER,
    CTA,
    HEADLINE,
    LANDING_STRIP,
    LOCK_TITLE,
    METHOD_PARAGRAPHS,
    PRICE_DOLLARS,
    QUESTIONS,
    QUIET_LINE,
    RESULTS_DISCLAIMER,
    RULES_BANNER,
    SHORT_DISCLAIMER,
    SOURCES,
    TAGLINE,
    TERMS_CHECKBOX,
    UNLOCK_BUTTON,
    privacy_markdown,
    terms_markdown,
)
from demo import DEMO_EMAIL, DEMO_USER_ID, demo_checkout_session, demo_retrieved_session, query_param
from engine import (
    MONTH_NAMES,
    build,
    depreciation_what_ifs,
    duration_label,
    make_sample,
    mileage_what_ifs,
    month_label,
    plan_from_dict,
)
from report import build_report_pdf
from states import STATE_CHOICES, normalize_state
from store import scenario_row, sort_newest_first, unlock_is_active
from theme import THEME_CSS

NAV_ITEMS = ("Home", "Run the numbers", "My comparisons", "How the math works", "Disclaimer", "Terms", "Privacy")
STATE_LABELS = tuple(f"{name} ({code})" for name, code in STATE_CHOICES)
LABEL_TO_CODE = {f"{name} ({code})": code for name, code in STATE_CHOICES}
CODE_TO_LABEL = {code: label for label, code in LABEL_TO_CODE.items()}
MONTH_LABELS = MONTH_NAMES[1:]


@dataclass
class Ctx:
    supabase: object
    stripe: object
    price_id: str | None
    app_url: str
    local_sandbox: bool
    unlock_token: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _money(value) -> str:
    if value is None:
        return "—"
    amount = Decimal(str(value))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _go(page: str):
    st.session_state["_nav_to"] = page


def _consume_nav():
    target = st.session_state.pop("_nav_to", None)
    if target:
        st.session_state.nav = target


def _init():
    defaults = {
        "nav": "Home",
        "show_results": False,
        "user_logged_in": False,
        "user_email": None,
        "user_id": None,
        "unlock_row": None,
        "residence": CODE_TO_LABEL["TX"],
        "nickname": "",
        "msrp": 0.0,
        "selling_price": 0.0,
        "lease_months": 36,
        "lease_apr": 6.0,
        "residual_percent": 55.0,
        "cap_reduction": 0.0,
        "acquisition_fee": 0.0,
        "disposition_fee": 0.0,
        "miles_allowed": 12000,
        "miles_expected": 12000,
        "overage_cents": 20.0,
        "buy_apr": 6.9,
        "buy_months": 60,
        "buy_down": 0.0,
        "buy_fees": 0.0,
        "tax_percent": 0.0,
        "depreciation_percent": 15.0,
        "opportunity_percent": 4.0,
        "selling_cost": 0.0,
        "start_year": 2027,
        "start_month_name": "January",
        "save_name": "My lease or buy check",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _apply_plan(plan):
    st.session_state.residence = CODE_TO_LABEL.get(plan.state, CODE_TO_LABEL["TX"])
    st.session_state.nickname = plan.nickname
    st.session_state.msrp = float(plan.msrp)
    st.session_state.selling_price = float(plan.selling_price)
    st.session_state.lease_months = plan.lease_months
    st.session_state.lease_apr = float(plan.lease_apr)
    st.session_state.residual_percent = float(plan.residual_percent)
    st.session_state.cap_reduction = float(plan.cap_reduction)
    st.session_state.acquisition_fee = float(plan.acquisition_fee)
    st.session_state.disposition_fee = float(plan.disposition_fee)
    st.session_state.miles_allowed = plan.miles_allowed
    st.session_state.miles_expected = plan.miles_expected
    st.session_state.overage_cents = float(plan.overage_cents)
    st.session_state.buy_apr = float(plan.buy_apr)
    st.session_state.buy_months = plan.buy_months
    st.session_state.buy_down = float(plan.buy_down)
    st.session_state.start_year = plan.start_year
    st.session_state.start_month_name = MONTH_NAMES[plan.start_month]
    st.session_state.buy_fees = float(plan.buy_fees)
    st.session_state.tax_percent = float(plan.tax_percent)
    st.session_state.depreciation_percent = float(plan.depreciation_percent)
    st.session_state.opportunity_percent = float(plan.opportunity_percent)
    st.session_state.selling_cost = float(plan.selling_cost)


def _sample_into_state(state: str = "TX"):
    _apply_plan(make_sample(state))
    st.session_state.save_name = "Sample sedan"


def _raw_from_state() -> dict:
    return {
        "state": LABEL_TO_CODE.get(st.session_state.residence, ""),
        "nickname": st.session_state.nickname,
        "msrp": st.session_state.msrp,
        "selling_price": st.session_state.selling_price,
        "lease_months": int(st.session_state.lease_months),
        "lease_apr": st.session_state.lease_apr,
        "residual_percent": st.session_state.residual_percent,
        "cap_reduction": st.session_state.cap_reduction,
        "acquisition_fee": st.session_state.acquisition_fee,
        "disposition_fee": st.session_state.disposition_fee,
        "miles_allowed": int(st.session_state.miles_allowed),
        "miles_expected": int(st.session_state.miles_expected),
        "overage_cents": st.session_state.overage_cents,
        "buy_apr": st.session_state.buy_apr,
        "buy_months": int(st.session_state.buy_months),
        "buy_down": st.session_state.buy_down,
        "buy_fees": st.session_state.buy_fees,
        "tax_percent": st.session_state.tax_percent,
        "depreciation_percent": st.session_state.depreciation_percent,
        "opportunity_percent": st.session_state.opportunity_percent,
        "selling_cost": st.session_state.selling_cost,
        "start_year": int(st.session_state.start_year),
        "start_month": MONTH_NAMES.index(st.session_state.start_month_name),
    }


def _result_from_state():
    return build(_raw_from_state())


def _load_plan(payload: dict):
    _apply_plan(plan_from_dict(payload))

def _auth_user(response):
    if response is None:
        return None
    user = getattr(response, "user", None)
    if user is None and isinstance(response, dict):
        user = response.get("user")
    return user


def _auth_session(response):
    if response is None:
        return None
    session = getattr(response, "session", None)
    if session is None and isinstance(response, dict):
        session = response.get("session")
    return session


def _remember(response):
    session = _auth_session(response)
    if not session:
        return
    access = session.get("access_token") if isinstance(session, dict) else getattr(session, "access_token", None)
    refresh = session.get("refresh_token") if isinstance(session, dict) else getattr(session, "refresh_token", None)
    if access and refresh:
        st.session_state["_sb_access_token"] = access
        st.session_state["_sb_refresh_token"] = refresh


def _restore(ctx: Ctx):
    access = st.session_state.get("_sb_access_token")
    refresh = st.session_state.get("_sb_refresh_token")
    if not access or not refresh or ctx.local_sandbox:
        return
    try:
        ctx.supabase.auth.set_session(access, refresh)
    except Exception:
        pass


def _unlock_rows(ctx: Ctx) -> list[dict]:
    user_id = st.session_state.get("user_id")
    if not user_id:
        return []
    try:
        result = ctx.supabase.table("unlocks").select("*").eq("user_id", user_id).eq("product", PRODUCT).execute()
        return list(result.data or [])
    except Exception:
        return []


def _load_unlock(ctx: Ctx):
    rows = _unlock_rows(ctx)
    st.session_state.unlock_row = rows[0] if rows and unlock_is_active(rows[0]) else None


def _save_unlock(ctx: Ctx, session, update: dict) -> str:
    if not ctx.unlock_token:
        st.error(UNLOCK_TOKEN_SETUP_ERROR)
        return "rejected"
    decision = commit_unlock(
        session=session,
        user_id=st.session_state.get("user_id"),
        email=st.session_state.get("user_email"),
        existing_rows=_unlock_rows(ctx),
        now_iso=update.get("paid_at") or _now(),
        expected_price_id=ctx.price_id,
        token=ctx.unlock_token,
        configured_token=ctx.unlock_token,
    )
    if not decision["recorded"]:
        if decision["reason"] == "already_unlocked":
            _load_unlock(ctx)
            return "already_unlocked"
        st.error("That checkout could not be applied to this account.")
        return "rejected"
    if ctx.local_sandbox:
        ctx.supabase.table("unlocks").insert(decision["update"]).execute()
        st.session_state.unlock_row = decision["update"]
        return "recorded"
    try:
        ctx.supabase.rpc(
            "record_lease_or_buy_unlock",
            {"p_session_id": decision["update"]["stripe_checkout_session_id"], "p_token": ctx.unlock_token},
        ).execute()
    except Exception:
        st.error("That checkout could not be applied to this account.")
        return "rejected"
    _load_unlock(ctx)
    if not st.session_state.get("unlock_row"):
        st.session_state.unlock_row = decision["update"]
    return "recorded"


def _complete_login(response):
    user = _auth_user(response)
    if user is None:
        st.error("Login succeeded, but no account was returned.")
        return
    _remember(response)
    st.session_state.user_logged_in = True
    st.session_state.user_email = getattr(user, "email", None) or (user.get("email") if isinstance(user, dict) else None)
    st.session_state.user_id = getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)
    st.session_state["_reload_unlock"] = True
    st.rerun()


def _sign_in(ctx: Ctx, email: str, password: str):
    if ctx.local_sandbox:
        from types import SimpleNamespace

        user = SimpleNamespace(id=DEMO_USER_ID, email=email)
        session = SimpleNamespace(access_token="demo-access", refresh_token="demo-refresh")
        return SimpleNamespace(user=user, session=session), None
    try:
        return ctx.supabase.auth.sign_in_with_password({"email": email, "password": password}), None
    except Exception as exc:
        return None, str(exc)


def _sign_up(ctx: Ctx, email: str, password: str):
    if ctx.local_sandbox:
        return _sign_in(ctx, email, password)
    try:
        return ctx.supabase.auth.sign_up({"email": email, "password": password}), None
    except Exception as exc:
        return None, str(exc)


def _sign_out(ctx: Ctx):
    try:
        ctx.supabase.auth.sign_out()
    except Exception:
        pass
    st.session_state.user_logged_in = False
    for key in ("user_email", "user_id", "unlock_row", "_sb_access_token", "_sb_refresh_token", "_checkout_url"):
        st.session_state[key] = None


def render_auth(ctx: Ctx, prefix: str):
    login_tab, signup_tab = st.tabs(["Log in", "Create account"])
    with login_tab:
        email = st.text_input("Email", key=f"{prefix}_login_email")
        password = st.text_input("Password", type="password", key=f"{prefix}_login_password")
        if st.button("Log in", key=f"{prefix}_login_button"):
            if not email or not password:
                st.error("Enter both email and password.")
            else:
                response, error = _sign_in(ctx, email.strip(), password)
                if error:
                    if "not confirmed" in error.lower():
                        st.error("Confirm your email first, then log in.")
                    else:
                        st.error(f"Login failed: {error}")
                else:
                    _complete_login(response)
    with signup_tab:
        email = st.text_input("Email", key=f"{prefix}_signup_email")
        password = st.text_input("Password", type="password", key=f"{prefix}_signup_password")
        if st.button("Create account", key=f"{prefix}_signup_button"):
            if not email or not password:
                st.error("Enter both email and password.")
            else:
                response, error = _sign_up(ctx, email.strip(), password)
                if error:
                    st.error(f"Sign up failed: {error}")
                elif _auth_user(response) is not None and not _auth_session(response):
                    st.info("Check your email and confirm the account, then log in. No subscription.")
                else:
                    _complete_login(response)


def _checkout_url(ctx: Ctx, state: str) -> str | None:
    reason = checkout_block_reason(
        state=state,
        agreed_to_terms=bool(st.session_state.get("agreed_terms")),
        price_id=ctx.price_id,
        logged_in=bool(st.session_state.get("user_logged_in")),
    )
    if reason:
        return None
    if st.session_state.get("_checkout_url") and st.session_state.get("_checkout_user_id") == st.session_state.user_id:
        return st.session_state._checkout_url
    params = onetime_checkout_params(
        st.session_state.user_id, st.session_state.user_email, ctx.price_id, ctx.app_url, state=state
    )
    if ctx.local_sandbox:
        session = demo_checkout_session(st.session_state.user_id, st.session_state.user_email)
    else:
        session = ctx.stripe.checkout.Session.create(**params)
    st.session_state._checkout_url = session.url
    st.session_state._checkout_user_id = st.session_state.user_id
    return session.url


def _handle_checkout_return(ctx: Ctx):
    status = query_param(st.query_params, "checkout")
    if status == "cancel":
        st.info("Checkout was canceled. Your free results are still here.")
        return
    if status != "success":
        return
    session_id = query_param(st.query_params, "session_id")
    st.session_state._checkout_url = None
    if not st.session_state.get("user_logged_in"):
        st.warning("Log in on this page so the payment can be matched to your account.")
        render_auth(ctx, "return")
        return
    if not session_id:
        _load_unlock(ctx)
        return
    if st.session_state.get("_handled_session") == session_id:
        return
    st.session_state._handled_session = session_id
    try:
        if ctx.local_sandbox:
            session = demo_retrieved_session(session_id, st.session_state.user_id, st.session_state.user_email)
        else:
            session = ctx.stripe.checkout.Session.retrieve(session_id, expand=["line_items"])
    except Exception as exc:
        st.error(f"Checkout could not be confirmed: {exc}")
        return
    decision = fulfillment_decision(
        session, st.session_state.user_id, st.session_state.user_email, st.session_state.get("unlock_row"), _now(), ctx.price_id
    )
    if decision["reason"] == "unlocked" and decision["update"]:
        outcome = _save_unlock(ctx, session, decision["update"])
        if outcome == "recorded":
            st.success("The full breakdown is unlocked on this account.")
        elif outcome == "already_unlocked":
            st.success("This payment was already applied.")
    elif decision["reason"] == "already_unlocked":
        st.success("This payment was already applied.")
    else:
        st.error("That checkout could not be applied to this account.")


def _apply_demo(ctx: Ctx):
    if st.session_state.get("_demo_applied") or not ctx.local_sandbox:
        return
    params = st.query_params
    view = query_param(params, "view")
    sample = query_param(params, "demo_sample") == "1"
    paid = query_param(params, "demo_user") == "paid"
    state = query_param(params, "demo_state") or "TX"
    if query_param(params, "demo_missing_price") == "1":
        ctx.price_id = None
    nav_for_view = {
        "home": "Home",
        "plan": "Run the numbers",
        "terms": "Terms",
        "privacy": "Privacy",
        "method": "How the math works",
        "disclaimer": "Disclaimer",
        "plans": "My comparisons",
    }
    if sample or view == "plan":
        _sample_into_state(state)
        st.session_state.show_results = view != "plan"
    if view in nav_for_view:
        st.session_state.nav = nav_for_view[view]
    elif sample:
        st.session_state.nav = "Run the numbers"
    if query_param(params, "demo_login") == "1" or paid:
        st.session_state.user_logged_in = True
        st.session_state.user_email = DEMO_EMAIL
        st.session_state.user_id = DEMO_USER_ID
    if query_param(params, "demo_terms") == "1":
        st.session_state.agreed_terms = True
    if paid:
        st.session_state.unlock_row = {
            "user_id": DEMO_USER_ID,
            "product": PRODUCT,
            "stripe_checkout_session_id": "cs_demo_paid",
            "paid_at": "2026-11-30T00:00:00+00:00",
        }
    st.session_state._demo_applied = True


def _footer():
    st.markdown(
        f"<p class='quiet-footer'>{html.escape(SHORT_DISCLAIMER)}</p>",
        unsafe_allow_html=True,
    )


def _rules():
    st.caption(RULES_BANNER)


def _full_disclaimer():
    with st.expander("Disclaimer", expanded=False):
        st.markdown(RESULTS_DISCLAIMER)


def _sidebar(ctx: Ctx):
    st.sidebar.markdown(f"**{HEADLINE}**")
    st.sidebar.caption("Independent lease worksheet")
    st.sidebar.radio("Menu", NAV_ITEMS, key="nav")
    if st.session_state.get("user_logged_in"):
        st.sidebar.caption(st.session_state.get("user_email") or "Signed in")
        if st.sidebar.button("Log out"):
            _sign_out(ctx)
            st.rerun()
        if st.sidebar.button("Delete my saved data"):
            _delete_my_data(ctx)
            st.rerun()
    else:
        with st.sidebar.expander("Log in to save comparisons"):
            render_auth(ctx, "side")


def _delete_my_data(ctx: Ctx):
    user_id = st.session_state.get("user_id")
    if not user_id:
        return
    try:
        ctx.supabase.table("lease_comparisons").delete().eq("user_id", user_id).execute()
        if ctx.local_sandbox:
            ctx.supabase.table("unlocks").delete().eq("user_id", user_id).eq("product", PRODUCT).execute()
        else:
            ctx.supabase.rpc("delete_my_lease_or_buy_unlock", {}).execute()
    except Exception as exc:
        st.error(f"Could not delete saved rows: {exc}")
        return
    _sign_out(ctx)
    st.session_state["_delete_note"] = (
        "Saved comparisons and the unlock record for this app were removed. "
        "To delete the login itself, email [CONTACT EMAIL]. Account data is removed within 30 days."
    )

def _landing():
    bullets = "".join(f"<li>{html.escape(item)}</li>" for item in BULLETS)
    st.markdown(
        f"<div class='hero'><h1>{html.escape(HEADLINE)}</h1><p class='tagline'>{html.escape(TAGLINE)}</p>"
        f"<p class='alt-tag'>{html.escape(ALT_TAGLINE)}</p><ul>{bullets}</ul></div>",
        unsafe_allow_html=True,
    )
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    st.markdown(f"<p class='quiet-footer'>{html.escape(LANDING_STRIP)}</p>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    if col1.button(CTA, type="primary"):
        st.session_state.show_results = False
        _go("Run the numbers")
        st.rerun()
    if col2.button("Try the sample car"):
        _sample_into_state("TX")
        st.session_state.show_results = True
        _go("Run the numbers")
        st.rerun()


def _entry():
    _rules()
    st.markdown("## The quote")
    st.caption(
        "Use a nickname. About a minute. "
        "Don't enter a VIN, a driver's license number, or a dealer login."
    )
    c1, c2, c3 = st.columns(3)
    c1.selectbox("State of residence", STATE_LABELS, key="residence")
    c2.selectbox("First payment", MONTH_LABELS, key="start_month_name")
    c3.number_input("Year of that payment", min_value=2024, max_value=2100, step=1, key="start_year")
    st.text_input("Nickname", key="nickname", max_chars=40, placeholder="Family sedan")
    left, right = st.columns(2)
    left.number_input("MSRP ($)", min_value=0.0, max_value=300_000.0, step=500.0, key="msrp", help="Residual is a percent of this, not of the selling price.")
    right.number_input("Selling price ($)", min_value=0.0, max_value=300_000.0, step=500.0, key="selling_price")
    st.markdown("**Lease**")
    a, b = st.columns(2)
    a.number_input("Lease term (months)", min_value=12, max_value=60, step=1, key="lease_months")
    b.number_input("Lease APR (%)", min_value=0.0, max_value=25.0, step=0.01, format="%.2f", key="lease_apr", help="Converted to a money factor by dividing the percent by 2,400.")
    c, d = st.columns(2)
    c.number_input("Residual (% of MSRP)", min_value=0.0, max_value=90.0, step=1.0, key="residual_percent")
    d.number_input("Cash due on the lease ($)", min_value=0.0, max_value=300_000.0, step=100.0, key="cap_reduction")
    e, f = st.columns(2)
    e.number_input("Acquisition fee ($)", min_value=0.0, max_value=5_000.0, step=5.0, key="acquisition_fee")
    f.number_input("Disposition fee ($)", min_value=0.0, max_value=5_000.0, step=5.0, key="disposition_fee")
    g, h = st.columns(2)
    g.number_input("Miles allowed per year", min_value=0, max_value=100_000, step=1000, key="miles_allowed")
    h.number_input("Miles you expect per year", min_value=0, max_value=100_000, step=1000, key="miles_expected")
    st.number_input("Charge per mile over the allowance (cents)", min_value=0.0, max_value=100.0, step=5.0, key="overage_cents")
    st.markdown("**Loan**")
    i, j = st.columns(2)
    i.number_input("Loan term (months)", min_value=12, max_value=84, step=1, key="buy_months")
    j.number_input("Loan APR (%)", min_value=0.0, max_value=25.0, step=0.01, format="%.2f", key="buy_apr")
    k, m = st.columns(2)
    k.number_input("Down payment ($)", min_value=0.0, max_value=300_000.0, step=100.0, key="buy_down")
    m.number_input("Fees rolled into the loan ($)", min_value=0.0, max_value=20_000.0, step=50.0, key="buy_fees")
    st.markdown("**Assumptions you can change**")
    n, p = st.columns(2)
    n.number_input("Sales tax (%)", min_value=0.0, max_value=15.0, step=0.01, format="%.2f", key="tax_percent", help="Your estimate. Added monthly on the lease and once on the selling price. Not a tax-return figure. Set it to 0 if the quote already includes tax.")
    p.number_input("Value lost per year (%)", min_value=0.0, max_value=40.0, step=1.0, key="depreciation_percent", help="Compounded. A resale assumption, not an offer from a buyer.")
    q, r = st.columns(2)
    q.number_input("Assumed yearly return on extra cash (%)", min_value=0.0, max_value=15.0, step=0.5, key="opportunity_percent", help="Applied only to the difference in cash due at the start. Not a forecast and not a fund.")
    r.number_input("Cost to sell the car at the end ($)", min_value=0.0, max_value=20_000.0, step=50.0, key="selling_cost")
    if st.button("See my cost preview", type="primary"):
        result = _result_from_state()
        if not result.ok:
            for error in result.errors:
                st.error(error)
        else:
            st.session_state.show_results = True
            st.rerun()


def _cost_chart(result):
    fig = go.Figure(
        go.Bar(
            x=["Lease", "Buy"],
            y=[float(result.lease_net), float(result.buy_net)],
            marker_color=["#1C2430", "#C2412F"],
            text=[_money(result.lease_net), _money(result.buy_net)],
            textposition="outside",
        )
    )
    top = max(float(result.lease_net), float(result.buy_net))
    fig.update_layout(
        height=320,
        margin=dict(l=8, r=8, t=28, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title=f"Net cost over {duration_label(result.plan.lease_months)}",
        yaxis_range=[0, top * 1.28],
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _balance_chart(result):
    window = [row for row in result.buy.rows if row.index <= result.plan.lease_months]
    fig = go.Figure(go.Scatter(
        x=[row.index for row in window],
        y=[float(row.balance) for row in window],
        mode="lines",
        line=dict(color="#1C2430", width=3),
        fill="tozeroy",
        fillcolor="rgba(28,36,48,0.08)",
    ))
    fig.update_layout(
        height=320,
        margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Month of the loan",
        yaxis_title="Loan balance during the comparison",
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _reading(result) -> str:
    lease_pay = result.lease.payment
    buy_pay = result.buy.scheduled_payment
    diff = buy_pay - lease_pay
    if diff > 0:
        lead = f"The lease payment is {_money(lease_pay)}, which is {_money(diff)} lower each month than the {_money(buy_pay)} loan payment."
    elif diff < 0:
        lead = f"The loan payment is {_money(buy_pay)}, which is {_money(-diff)} lower each month than the {_money(lease_pay)} lease payment."
    else:
        lead = f"The monthly payment is {_money(lease_pay)} either way."
    span = duration_label(result.plan.lease_months)
    if result.lower == "buy":
        verdict = f"Over {span}, buying costs less by {_money(result.gap)}, once the car is sold at the depreciation you typed."
    elif result.lower == "lease":
        verdict = f"Over {span}, leasing costs less by {_money(result.gap)}, once the car is sold at the depreciation you typed."
    else:
        verdict = f"Over {span}, the two paths cost the same."
    return (
        lead + " " + verdict + " "
        "This comparison assumes you hand the leased car back and sell the financed car at the end. It is not a recommendation."
    )


def _checkout_panel(ctx: Ctx, state: str):
    st.caption(CHECKOUT_DISCLAIMER)
    st.checkbox(TERMS_CHECKBOX, key="agreed_terms")
    st.caption("Read the Terms (in the menu) before checking the box. Checkout stays closed until it's checked.")
    if not ctx.price_id:
        st.error(PRICE_SETUP_ERROR)
        return
    if not ctx.local_sandbox and not ctx.unlock_token:
        st.error(UNLOCK_TOKEN_SETUP_ERROR)
        return
    if not st.session_state.get("agreed_terms"):
        st.caption("Check the box to agree to the Terms before checkout.")
        return
    if not st.session_state.get("user_logged_in"):
        st.markdown("**Create an account or log in so the breakdown stays unlocked. No subscription.**")
        render_auth(ctx, "pay")
        return
    if ctx.local_sandbox:
        st.caption("Local demo: this button does not contact Stripe.")
    try:
        url = _checkout_url(ctx, state)
    except Exception as exc:
        st.error(str(exc))
        return
    if url:
        st.link_button(CHECKOUT_BUTTON, url, type="primary")
    else:
        st.info("Checkout is not available for this visit.")


def _card(title: str, big: str, small: str, color: str = ""):
    klass = f"big {color}".strip()
    st.markdown(
        f"<div class='card'>{html.escape(title)}<p class='{klass}'>{html.escape(big)}</p><small>{html.escape(small)}</small></div>",
        unsafe_allow_html=True,
    )


def _results(ctx: Ctx):
    result = _result_from_state()
    if not result.ok:
        for error in result.errors:
            st.error(error)
        if st.button("Edit the quote"):
            st.session_state.show_results = False
            st.rerun()
        return
    unlocked = unlock_is_active(st.session_state.get("unlock_row"))
    st.markdown("## Cost preview")
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    _rules()
    _full_disclaimer()
    st.write(_reading(result))
    who = {"lease": "Leasing costs less", "buy": "Buying costs less", "tie": "Same cost"}[result.lower]
    color = "mint"
    c1, c2, c3 = st.columns(3)
    with c1:
        _card("Lease payment", _money(result.lease.payment), "Depreciation, rent charge, and the tax you typed")
    with c2:
        _card("Loan payment", _money(result.buy.scheduled_payment), "Principal and interest on the amount financed")
    with c3:
        _card(who, _money(result.gap), f"Over {duration_label(result.plan.lease_months)}, after a sale of the financed car", color)
    st.markdown("### Net cost over the comparison")
    _cost_chart(result)
    if unlocked:
        _paid_report(result)
    else:
        st.markdown("### Free preview")
        st.markdown(
            f"<div class='line'><b>Due at signing on the lease</b><span class='amt'>{_money(result.lease.due_at_signing)}</span><br>"
            "Cash you put on the lease, plus the first payment. Mileage and the disposition fee come at the end.</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div class='line blur-target'><span class='amt'>$•••</span><b>Payment build-up</b><br>"
            "Depreciation, rent charge, tax, equity, and the miles</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div class='lock'><b>{html.escape(LOCK_TITLE)}</b><ul>"
            "<li>How the lease payment splits into depreciation, rent charge, and tax</li>"
            "<li>Cash due at signing, mileage charges, and the equity if you sell</li>"
            "<li>What changes if the car loses value faster, or you drive more miles</li>"
            "<li>A CSV and a PDF you can keep with the worksheet</li></ul>"
            "No subscription. This does not send a credit application or contact a dealer.</div>",
            unsafe_allow_html=True,
        )
        with st.expander(UNLOCK_BUTTON, expanded=bool(st.session_state.get("agreed_terms"))):
            _checkout_panel(ctx, result.plan.state)
    _save_panel(ctx, result)
    if st.button("Edit the quote"):
        st.session_state.show_results = False
        st.rerun()


def _schedule_frame(result) -> pd.DataFrame:
    rows = []
    for row in result.buy.rows:
        if row.index > result.plan.lease_months:
            break
        rows.append({
            "Month": month_label(row.year, row.month),
            "Payment": _money(row.payment),
            "Interest": _money(row.interest),
            "Principal": _money(row.principal),
            "Balance": _money(row.balance),
        })
    return pd.DataFrame(rows)


def _paid_report(result):
    st.success("Full breakdown unlocked.")
    lease, buy, plan = result.lease, result.buy, result.plan
    st.markdown("### Payment build-up")
    build_rows = pd.DataFrame([
        {"Piece": "Residual (percent of MSRP)", "Amount": _money(lease.residual)},
        {"Piece": "Amount financed on the lease", "Amount": _money(lease.adjusted_cap)},
        {"Piece": "Monthly depreciation", "Amount": _money(lease.depreciation)},
        {"Piece": "Monthly rent charge", "Amount": _money(lease.rent_charge)},
        {"Piece": "Monthly tax you typed", "Amount": _money(lease.monthly_tax)},
        {"Piece": "Lease payment", "Amount": _money(lease.payment)},
        {"Piece": "Money factor", "Amount": str(lease.money_factor)},
    ])
    st.dataframe(build_rows, hide_index=True, width="stretch")
    st.caption(f"Money factor is {plan.lease_apr}% divided by 2,400. That shortcut is not a legal APR.")
    cash_rows = pd.DataFrame([
        {"Path": "Lease", "At signing": _money(lease.due_at_signing), "Later": _money(lease.total_cash - lease.due_at_signing), "Net": _money(result.lease_net)},
        {"Path": "Buy", "At signing": _money(plan.buy_down), "Later": _money(buy.payments_in_window), "Net": _money(result.buy_net)},
    ])
    st.dataframe(cash_rows, hide_index=True, width="stretch")
    equity_word = "equity you would keep" if buy.equity >= 0 else "amount you would still owe after the sale"
    st.write(
        f"If you sell at the depreciation you typed, the car is worth {_money(buy.resale)} and the loan still has "
        f"{_money(buy.remaining_balance)} on it. That is {_money(buy.equity)} of {equity_word}, after a selling cost of {_money(plan.selling_cost)}."
    )
    st.write(
        f"The path that pays more cash at the start is charged {_money(result.opportunity_cost)} of assumed growth "
        f"at {plan.opportunity_percent}%. That charge lands on the {result.opportunity_on} path."
    )
    st.write(
        f"If you kept the financed car until the loan ended, interest on that loan would be {_money(buy.total_interest)} "
        f"over {duration_label(buy.months)}. That is a different question from the comparison above."
    )
    st.markdown("### Loan balance during the comparison")
    _balance_chart(result)
    st.markdown("### If the car lost value at a different rate")
    st.caption("Same payments. Only the resale assumption changes. This is not a forecast.")
    dep_rows = []
    for row in depreciation_what_ifs(plan):
        dep_rows.append({
            "Depreciation": row.label,
            "Lower cost": row.lower,
            "Gap": _money(row.gap),
            "Lease net": _money(row.lease_net),
            "Buy net": _money(row.buy_net),
        })
    st.dataframe(pd.DataFrame(dep_rows), hide_index=True, width="stretch")
    st.markdown("### If you drove more miles")
    mile_rows = []
    for row in mileage_what_ifs(plan):
        mile_rows.append({
            "Miles": row.label,
            "Lower cost": row.lower,
            "Gap": _money(row.gap),
            "Lease net": _money(row.lease_net),
        })
    st.dataframe(pd.DataFrame(mile_rows), hide_index=True, width="stretch")
    frame = _schedule_frame(result)
    st.markdown("### Month by month")
    st.caption("The loan during the comparison. The CSV has these rows.")
    st.dataframe(frame, hide_index=True, width="stretch", height=360)
    st.download_button(
        "Download schedule (CSV)",
        frame.to_csv(index=False).encode("utf-8"),
        file_name="lease-or-buy.csv",
        mime="text/csv",
    )
    try:
        st.download_button(
            "Download the report (PDF)",
            build_report_pdf(result),
            file_name="lease-or-buy.pdf",
            mime="application/pdf",
        )
    except Exception:
        st.caption("The PDF could not be built for this comparison.")
    st.markdown("### Check these before you rely on the breakdown")
    for question in QUESTIONS:
        st.markdown(f"- {question}")


def _save_panel(ctx: Ctx, result):
    if not st.session_state.get("user_logged_in"):
        return
    with st.expander("Save this comparison"):
        name = st.text_input("Name", key="save_name")
        if st.button("Save comparison"):
            try:
                ctx.supabase.table("lease_comparisons").insert(
                    scenario_row(st.session_state.user_id, name, result, _now())
                ).execute()
                st.success("Saved.")
            except Exception as exc:
                st.error(f"Could not save: {exc}")


def _my_comparisons(ctx: Ctx):
    st.markdown("## My comparisons")
    if not st.session_state.get("user_logged_in"):
        st.info("Log in from the menu to save a comparison and open it again.")
        return
    try:
        rows = ctx.supabase.table("lease_comparisons").select("*").eq("user_id", st.session_state.user_id).execute().data or []
    except Exception as exc:
        st.error(f"Could not load saved comparisons: {exc}")
        return
    if not rows:
        st.caption("No saved comparisons yet.")
        return
    for row in sort_newest_first(rows):
        summary = row.get("summary") or {}
        st.markdown(
            f"<div class='line'><b>{html.escape(row.get('name') or 'Comparison')}</b> · {html.escape(str(summary.get('lower') or ''))}"
            f" by {_money(summary.get('gap'))}</div>",
            unsafe_allow_html=True,
        )
        if st.button("Open", key=f"open_{row.get('id')}"):
            _load_plan(row.get("inputs") or {})
            st.session_state.show_results = True
            _go("Run the numbers")
            st.rerun()


def _method():
    _rules()
    st.markdown("## How the math works")
    for paragraph in METHOD_PARAGRAPHS:
        st.write(paragraph)
    st.markdown("### Sources")
    for label, url in SOURCES:
        st.markdown(f"- [{label}]({url})")
    _full_disclaimer()


def _disclaimer_page():
    st.markdown("## Disclaimer")
    st.caption(QUIET_LINE)
    for text in (SHORT_DISCLAIMER, LANDING_STRIP, RESULTS_DISCLAIMER, CHECKOUT_DISCLAIMER):
        st.markdown(text)


def run(ctx: Ctx):
    st.markdown(THEME_CSS, unsafe_allow_html=True)
    _init()
    _apply_demo(ctx)
    _consume_nav()
    requested = query_param(st.query_params, "page")
    if requested in NAV_ITEMS:
        st.session_state.nav = requested
        try:
            del st.query_params["page"]
        except Exception:
            pass
    _restore(ctx)
    if st.session_state.pop("_reload_unlock", False):
        _load_unlock(ctx)
    if st.session_state.get("_delete_note"):
        st.success(st.session_state.pop("_delete_note"))
    if not ctx.price_id:
        st.error(PRICE_SETUP_ERROR)
    if not ctx.local_sandbox and not ctx.unlock_token:
        st.error(UNLOCK_TOKEN_SETUP_ERROR)
    _handle_checkout_return(ctx)
    _sidebar(ctx)
    page = st.session_state.get("nav") or "Home"
    if page == "Home":
        _landing()
    elif page == "Run the numbers":
        if st.session_state.get("show_results"):
            _results(ctx)
        else:
            _entry()
    elif page == "My comparisons":
        _my_comparisons(ctx)
    elif page == "How the math works":
        _method()
    elif page == "Disclaimer":
        _disclaimer_page()
    elif page == "Terms":
        st.markdown(terms_markdown())
    elif page == "Privacy":
        st.markdown(privacy_markdown())
    _footer()
