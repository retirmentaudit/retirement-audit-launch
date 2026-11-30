"""Streamlit screens for Refinance Break-Even."""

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
    duration_label,
    make_sample,
    month_label,
    plan_from_dict,
    rate_what_ifs,
    simple_break_even_text,
    term_what_ifs,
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
        "balance": 0.0,
        "current_apr": 7.25,
        "payments_left": 360,
        "current_extra": 0.0,
        "new_apr": 6.125,
        "new_years": 30,
        "new_extra": 0.0,
        "closing_costs": 0.0,
        "cash_at_closing": 0.0,
        "horizon_years": 7,
        "start_year": 2027,
        "start_month_name": "January",
        "save_name": "My refinance check",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _sample_into_state(state: str = "TX"):
    plan = make_sample(state)
    st.session_state.residence = CODE_TO_LABEL.get(plan.state, CODE_TO_LABEL["TX"])
    st.session_state.balance = float(plan.balance)
    st.session_state.current_apr = float(plan.current_apr)
    st.session_state.payments_left = plan.remaining_months
    st.session_state.current_extra = float(plan.current_extra)
    st.session_state.new_apr = float(plan.new_apr)
    st.session_state.new_years = plan.new_months // 12
    st.session_state.new_extra = float(plan.new_extra)
    st.session_state.closing_costs = float(plan.closing_costs)
    st.session_state.cash_at_closing = float(plan.cash_at_closing)
    st.session_state.horizon_years = max(1, plan.horizon_months // 12)
    st.session_state.start_year = plan.start_year
    st.session_state.start_month_name = MONTH_NAMES[plan.start_month]
    st.session_state.save_name = "Sample refinance"


def _raw_from_state() -> dict:
    return {
        "state": LABEL_TO_CODE.get(st.session_state.residence, ""),
        "balance": st.session_state.balance,
        "current_apr": st.session_state.current_apr,
        "remaining_months": int(st.session_state.payments_left),
        "current_extra": st.session_state.current_extra,
        "new_apr": st.session_state.new_apr,
        "new_months": int(st.session_state.new_years) * 12,
        "new_extra": st.session_state.new_extra,
        "closing_costs": st.session_state.closing_costs,
        "cash_at_closing": st.session_state.cash_at_closing,
        "horizon_months": int(st.session_state.horizon_years) * 12,
        "start_year": int(st.session_state.start_year),
        "start_month": MONTH_NAMES.index(st.session_state.start_month_name),
    }


def _result_from_state():
    return build(_raw_from_state())


def _load_plan(payload: dict):
    plan = plan_from_dict(payload)
    st.session_state.residence = CODE_TO_LABEL.get(normalize_state(plan.state) or "TX", CODE_TO_LABEL["TX"])
    st.session_state.balance = float(plan.balance)
    st.session_state.current_apr = float(plan.current_apr)
    st.session_state.payments_left = plan.remaining_months
    st.session_state.current_extra = float(plan.current_extra)
    st.session_state.new_apr = float(plan.new_apr)
    st.session_state.new_years = max(1, plan.new_months // 12)
    st.session_state.new_extra = float(plan.new_extra)
    st.session_state.closing_costs = float(plan.closing_costs)
    st.session_state.cash_at_closing = float(plan.cash_at_closing)
    st.session_state.horizon_years = max(1, plan.horizon_months // 12)
    st.session_state.start_year = plan.start_year
    st.session_state.start_month_name = MONTH_NAMES[plan.start_month]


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
            "record_refinance_unlock",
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
            st.success("The full report is unlocked on this account.")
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
    st.sidebar.caption("Independent refinance worksheet")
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
        ctx.supabase.table("refinance_scenarios").delete().eq("user_id", user_id).execute()
        if ctx.local_sandbox:
            ctx.supabase.table("unlocks").delete().eq("user_id", user_id).eq("product", PRODUCT).execute()
        else:
            ctx.supabase.rpc("delete_my_refinance_unlock", {}).execute()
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
    if col2.button("Try the sample loan"):
        _sample_into_state("TX")
        st.session_state.show_results = True
        _go("Run the numbers")
        st.rerun()


def _entry():
    _rules()
    st.markdown("## The loan you have, and the one you were quoted")
    st.caption(
        "Use the payoff balance from a statement. About a minute. "
        "Don't enter a loan number, an account number, a Social Security number, or a servicer password."
    )
    c1, c2, c3 = st.columns(3)
    c1.selectbox("State of residence", STATE_LABELS, key="residence")
    c2.selectbox("First new payment", MONTH_LABELS, key="start_month_name")
    c3.number_input("Year of that payment", min_value=2024, max_value=2100, step=1, key="start_year")
    left, right = st.columns(2)
    left.number_input("Payoff balance ($)", min_value=0.0, max_value=2_000_000.0, step=1000.0, key="balance")
    right.number_input("Current APR (%)", min_value=0.0, max_value=25.0, step=0.125, key="current_apr", format="%.3f")
    left2, right2 = st.columns(2)
    left2.number_input(
        "Payments still left",
        min_value=1,
        max_value=480,
        step=1,
        key="payments_left",
        help="A 30-year loan has 360 payments. 26 years left is 312.",
    )
    right2.number_input("New APR (%)", min_value=0.0, max_value=25.0, step=0.125, key="new_apr", format="%.3f")
    left3, right3 = st.columns(2)
    left3.number_input("New term (years)", min_value=1, max_value=40, step=1, key="new_years")
    right3.number_input(
        "Years you expect to keep the loan",
        min_value=1,
        max_value=40,
        step=1,
        key="horizon_years",
        help="The ahead or behind figure uses this many years, or the month the longer loan ends if that is sooner.",
    )
    left4, right4 = st.columns(2)
    left4.number_input(
        "Closing costs the refinance causes ($)",
        min_value=0.0,
        max_value=200_000.0,
        step=100.0,
        key="closing_costs",
        help="Leave out escrow deposits for taxes and insurance you would pay anyway.",
    )
    right4.number_input(
        "Cash you will pay at closing ($)",
        min_value=0.0,
        max_value=200_000.0,
        step=100.0,
        key="cash_at_closing",
        help="The rest of the closing costs is added to the new balance.",
    )
    with st.expander("I already pay extra, or I would on the new loan"):
        e1, e2 = st.columns(2)
        e1.number_input("Extra each month on the current loan ($)", min_value=0.0, max_value=100_000.0, step=50.0, key="current_extra")
        e2.number_input("Extra each month on the new loan ($)", min_value=0.0, max_value=100_000.0, step=50.0, key="new_extra")
    if st.button("See my break-even preview", type="primary"):
        result = _result_from_state()
        if not result.ok:
            for error in result.errors:
                st.error(error)
        else:
            st.session_state.show_results = True
            st.rerun()


def _payment_chart(result):
    fig = go.Figure(
        go.Bar(
            x=["Current loan", "New loan"],
            y=[float(result.keep.scheduled_payment), float(result.refi.scheduled_payment)],
            marker_color=["#8A8175", "#1C2430"],
            text=[_money(result.keep.scheduled_payment), _money(result.refi.scheduled_payment)],
            textposition="outside",
        )
    )
    top = max(float(result.keep.scheduled_payment), float(result.refi.scheduled_payment))
    fig.update_layout(
        height=320,
        margin=dict(l=8, r=8, t=28, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Principal and interest each month",
        yaxis_range=[0, top * 1.28],
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _balance_chart(result):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=[row.index for row in result.keep.rows],
        y=[float(row.balance) for row in result.keep.rows],
        name="Current loan",
        line=dict(color="#8A8175", width=3),
    ))
    fig.add_trace(go.Scatter(
        x=[row.index for row in result.refi.rows],
        y=[float(row.balance) for row in result.refi.rows],
        name="New loan",
        line=dict(color="#1C2430", width=3),
    ))
    fig.update_layout(
        height=340,
        margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Month",
        yaxis_title="Balance still owed",
        legend=dict(orientation="h"),
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _reading(result) -> str:
    savings = result.payment_savings
    current = _money(result.keep.scheduled_payment)
    new = _money(result.refi.scheduled_payment)
    if savings > 0:
        lead = f"The new principal-and-interest payment is {new}, which is {_money(savings)} lower than the {current} payment on the current loan."
    elif savings < 0:
        lead = f"The new principal-and-interest payment is {new}, which is {_money(-savings)} higher than the {current} payment on the current loan."
    else:
        lead = f"The principal-and-interest payment stays {current}."
    ahead = result.horizon.ahead
    span = duration_label(result.horizon.month)
    if result.horizon.month < result.plan.horizon_months:
        span += ", when the longer loan ends"
    if ahead > 0:
        horizon = (
            f"After {span}, refinancing is ahead by {_money(ahead)}. "
            "Ahead means cash you have paid plus the balance you still owe is lower on the new loan."
        )
    elif ahead < 0:
        horizon = (
            f"After {span}, refinancing is behind by {_money(-ahead)}. "
            "Behind means cash you have paid plus the balance you still owe is higher on the new loan."
        )
    else:
        horizon = f"After {span}, the two loans match on cash paid plus the balance still owed."
    if result.true_breakeven_month:
        true = (
            f"On that measure, refinancing pulls ahead in {duration_label(result.true_breakeven_month)}. "
            "A lower payment can still leave you behind for a while, because closing costs and a longer term keep a balance outstanding."
        )
    else:
        true = "On that measure, refinancing does not pull ahead before both loans would be paid off."
    return " ".join([lead, simple_break_even_text(result), horizon, true])


def _cost_sentence(result) -> str:
    plan = result.plan
    if plan.rolled_costs > 0 and plan.cash_at_closing > 0:
        return (
            f"Of the closing costs, {_money(plan.cash_at_closing)} is paid in cash and {_money(plan.rolled_costs)} "
            f"is added to the balance. The new loan starts at {_money(plan.new_principal)}."
        )
    if plan.rolled_costs > 0:
        return (
            f"The closing costs are added to the balance, so the new loan starts at {_money(plan.new_principal)} "
            f"instead of {_money(plan.balance)}."
        )
    if plan.closing_costs > 0:
        return f"Closing costs of {_money(plan.closing_costs)} are paid in cash. The new loan starts at {_money(plan.new_principal)}."
    return "No closing costs were entered. The new loan starts at the same balance."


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
        st.markdown("**Create an account or log in so the report stays unlocked. No subscription.**")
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
        if st.button("Edit the loans"):
            st.session_state.show_results = False
            st.rerun()
        return
    unlocked = unlock_is_active(st.session_state.get("unlock_row"))
    st.markdown("## Break-even preview")
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    _rules()
    _full_disclaimer()
    st.write(_reading(result))
    st.caption(_cost_sentence(result))
    ahead = result.horizon.ahead
    c1, c2, c3 = st.columns(3)
    with c1:
        _card("New principal and interest", _money(result.refi.scheduled_payment), f"Current loan {_money(result.keep.scheduled_payment)}")
    with c2:
        simple = duration_label(result.simple_breakeven_months) if result.simple_breakeven_months else "Not from the payment"
        _card("Payment break-even", simple, "Cash at closing divided by the payment difference")
    with c3:
        color = "mint" if ahead > 0 else "coral" if ahead < 0 else ""
        word = "Ahead" if ahead > 0 else "Behind" if ahead < 0 else "Even"
        _card(
            f"{word} after {duration_label(result.horizon.month)}",
            _money(abs(ahead)),
            "Cash paid plus the balance still owed",
            color,
        )
    st.markdown("### Monthly principal and interest")
    _payment_chart(result)
    if unlocked:
        _paid_report(result)
    else:
        st.markdown("### Free preview")
        first_keep = result.keep.rows[0]
        first_new = result.refi.rows[0]
        st.caption(f"First month, {month_label(first_keep.year, first_keep.month)}:")
        st.markdown(
            f"<div class='line'><b>Current loan</b><span class='amt'>{_money(first_keep.balance)} left</span><br>"
            f"Payment {_money(first_keep.payment)}, of which {_money(first_keep.interest)} is interest.</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div class='line'><b>New loan</b><span class='amt'>{_money(first_new.balance)} left</span><br>"
            f"Payment {_money(first_new.payment)}, of which {_money(first_new.interest)} is interest.</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div class='line blur-target'><span class='amt'>$•••</span><b>Later months</b><br>"
            "Both balances, the interest, and the month the new loan pulls ahead</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div class='lock'><b>{html.escape(LOCK_TITLE)}</b><ul>"
            "<li>Both loans side by side, with total interest and the month each one ends</li>"
            "<li>A year-by-year snapshot and every month after that</li>"
            "<li>The same costs a quarter or half point away, and at 15 and 30 years</li>"
            "<li>A CSV and a PDF you can keep with the worksheet</li></ul>"
            "No subscription. This does not lock a rate or send an application to a lender.</div>",
            unsafe_allow_html=True,
        )
        with st.expander(UNLOCK_BUTTON, expanded=bool(st.session_state.get("agreed_terms"))):
            _checkout_panel(ctx, result.plan.state)
    _save_panel(ctx, result)
    if st.button("Edit the loans"):
        st.session_state.show_results = False
        st.rerun()


def _when(month: int | None) -> str:
    return duration_label(month) if month else "Does not pull ahead"


def _schedule_frame(result) -> pd.DataFrame:
    keep = {row.index: row for row in result.keep.rows}
    refi = {row.index: row for row in result.refi.rows}
    limit = max(result.keep.months, result.refi.months)
    keep_paid = Decimal("0.00")
    refi_paid = result.plan.cash_at_closing
    keep_balance = result.plan.balance
    refi_balance = result.plan.new_principal
    rows = []
    for month in range(1, limit + 1):
        left = keep.get(month)
        right = refi.get(month)
        if left:
            keep_paid += left.payment
            keep_balance = left.balance
        if right:
            refi_paid += right.payment
            refi_balance = right.balance
        stamp = left or right
        ahead = (keep_paid + keep_balance) - (refi_paid + refi_balance)
        rows.append({
            "Month": month,
            "Date": month_label(stamp.year, stamp.month),
            "Current payment": _money(left.payment) if left else "—",
            "Current interest": _money(left.interest) if left else "—",
            "Current balance": _money(keep_balance),
            "New payment": _money(right.payment) if right else "—",
            "New interest": _money(right.interest) if right else "—",
            "New balance": _money(refi_balance),
            "New loan costs less by": _money(ahead),
        })
    return pd.DataFrame(rows)


def _paid_report(result):
    st.success("Full report unlocked.")
    keep, refi = result.keep, result.refi
    st.markdown("### The two loans")
    summary = pd.DataFrame([
        {
            "Loan": "Current",
            "Balance at the start": _money(keep.principal),
            "APR": f"{keep.apr}%",
            "Payment": _money(keep.scheduled_payment),
            "Pays off": duration_label(keep.months),
            "Interest": _money(keep.total_interest),
        },
        {
            "Loan": "New",
            "Balance at the start": _money(refi.principal),
            "APR": f"{refi.apr}%",
            "Payment": _money(refi.scheduled_payment),
            "Pays off": duration_label(refi.months),
            "Interest": _money(refi.total_interest),
        },
    ])
    st.dataframe(summary, hide_index=True, width="stretch")
    st.markdown("### Balance still owed")
    _balance_chart(result)
    st.markdown("### If the quoted rate were different")
    st.caption("Same balance, costs, and term. Only the new rate moves. This is arithmetic, not a rate quote.")
    rate_rows = []
    for row in rate_what_ifs(result.plan):
        rate_rows.append({
            "Case": row.label,
            "APR": f"{row.apr}%",
            "Payment": _money(row.payment),
            "Pulls ahead": _when(row.true_breakeven_month),
            "At your horizon": _money(row.horizon_ahead),
        })
    st.dataframe(pd.DataFrame(rate_rows), hide_index=True, width="stretch")
    st.markdown("### If the new loan were 15 or 30 years")
    st.caption("A higher payment can still pull ahead, because the balance falls faster. The horizon figure is the one that shows it.")
    term_rows = []
    for row in term_what_ifs(result.plan):
        term_rows.append({
            "Case": row.label,
            "Payment": _money(row.payment),
            "Pulls ahead": _when(row.true_breakeven_month),
            "At your horizon": _money(row.horizon_ahead),
        })
    st.dataframe(pd.DataFrame(term_rows), hide_index=True, width="stretch")
    frame = _schedule_frame(result)
    yearly = frame[frame["Month"] % 12 == 0]
    st.markdown("### Once a year")
    st.dataframe(yearly, hide_index=True, width="stretch")
    st.markdown("### Month by month")
    st.dataframe(frame, hide_index=True, width="stretch", height=360)
    st.download_button(
        "Download schedule (CSV)",
        frame.to_csv(index=False).encode("utf-8"),
        file_name="refinance-schedule.csv",
        mime="text/csv",
    )
    try:
        st.download_button(
            "Download the report (PDF)",
            build_report_pdf(result),
            file_name="refinance-break-even.pdf",
            mime="application/pdf",
        )
    except Exception:
        st.caption("The PDF could not be built for this comparison.")
    st.markdown("### Check these before you rely on the schedule")
    for question in QUESTIONS:
        st.markdown(f"- {question}")


def _save_panel(ctx: Ctx, result):
    if not st.session_state.get("user_logged_in"):
        return
    with st.expander("Save this comparison"):
        name = st.text_input("Name", key="save_name")
        if st.button("Save comparison"):
            try:
                ctx.supabase.table("refinance_scenarios").insert(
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
        rows = ctx.supabase.table("refinance_scenarios").select("*").eq("user_id", st.session_state.user_id).execute().data or []
    except Exception as exc:
        st.error(f"Could not load saved comparisons: {exc}")
        return
    if not rows:
        st.caption("No saved comparisons yet.")
        return
    for row in sort_newest_first(rows):
        summary = row.get("summary") or {}
        ahead = summary.get("horizon_ahead")
        st.markdown(
            f"<div class='line'><b>{html.escape(row.get('name') or 'Comparison')}</b> · balance {_money(summary.get('balance'))}"
            f" · horizon {_money(ahead)}</div>",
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
