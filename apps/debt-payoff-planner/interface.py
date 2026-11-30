"""Streamlit screens for Debt Payoff Planner."""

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
    METHOD_LABELS,
    MONTH_NAMES,
    build_plan,
    duration_label,
    extra_scenarios,
    interest_saved,
    make_sample,
    month_label,
    plan_from_dict,
)
from report import build_report_pdf
from states import STATE_CHOICES, normalize_state
from store import plan_row, sort_newest_first, unlock_is_active
from theme import THEME_CSS

NAV_ITEMS = ("Home", "Run the numbers", "My plans", "How the math works", "Disclaimer", "Terms", "Privacy")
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
        "extra_payment": 0.0,
        "start_year": 2026,
        "start_month_name": "December",
        "show_more": False,
        "save_name": "My payoff plan",
    }
    for index in range(6):
        defaults[f"debt_{index}_name"] = ""
        defaults[f"debt_{index}_balance"] = 0.0
        defaults[f"debt_{index}_apr"] = 0.0
        defaults[f"debt_{index}_minimum"] = 0.0
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _sample_into_state(state: str = "TX"):
    plan = make_sample(state)
    st.session_state.residence = CODE_TO_LABEL.get(plan.state, CODE_TO_LABEL["TX"])
    st.session_state.extra_payment = float(plan.extra_payment)
    st.session_state.start_year = plan.start_year
    st.session_state.start_month_name = MONTH_NAMES[plan.start_month]
    st.session_state.show_more = len(plan.debts) > 3
    for index in range(6):
        if index < len(plan.debts):
            debt = plan.debts[index]
            st.session_state[f"debt_{index}_name"] = debt.name
            st.session_state[f"debt_{index}_balance"] = float(debt.balance)
            st.session_state[f"debt_{index}_apr"] = float(debt.apr)
            st.session_state[f"debt_{index}_minimum"] = float(debt.minimum)
        else:
            st.session_state[f"debt_{index}_name"] = ""
            st.session_state[f"debt_{index}_balance"] = 0.0
            st.session_state[f"debt_{index}_apr"] = 0.0
            st.session_state[f"debt_{index}_minimum"] = 0.0
    st.session_state.save_name = "Sample payoff plan"


def _rows_from_state() -> list[dict]:
    rows = []
    for index in range(6):
        rows.append(
            {
                "name": st.session_state.get(f"debt_{index}_name") or "",
                "balance": st.session_state.get(f"debt_{index}_balance") or 0,
                "apr": st.session_state.get(f"debt_{index}_apr") or 0,
                "minimum": st.session_state.get(f"debt_{index}_minimum") or 0,
            }
        )
    return rows


def _comparison_from_state():
    month = MONTH_NAMES.index(st.session_state.start_month_name)
    return build_plan(
        _rows_from_state(),
        st.session_state.extra_payment,
        int(st.session_state.start_year),
        month,
        LABEL_TO_CODE.get(st.session_state.residence, ""),
    )


def _load_plan(payload: dict):
    plan = plan_from_dict(payload)
    st.session_state.residence = CODE_TO_LABEL.get(normalize_state(plan.state) or "TX", CODE_TO_LABEL["TX"])
    st.session_state.extra_payment = float(plan.extra_payment)
    st.session_state.start_year = plan.start_year
    st.session_state.start_month_name = MONTH_NAMES[plan.start_month]
    st.session_state.show_more = len(plan.debts) > 3
    for index in range(6):
        if index < len(plan.debts):
            debt = plan.debts[index]
            st.session_state[f"debt_{index}_name"] = debt.name
            st.session_state[f"debt_{index}_balance"] = float(debt.balance)
            st.session_state[f"debt_{index}_apr"] = float(debt.apr)
            st.session_state[f"debt_{index}_minimum"] = float(debt.minimum)
        else:
            st.session_state[f"debt_{index}_name"] = ""
            st.session_state[f"debt_{index}_balance"] = 0.0
            st.session_state[f"debt_{index}_apr"] = 0.0
            st.session_state[f"debt_{index}_minimum"] = 0.0


# ---------- auth and unlock ----------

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
            "record_debt_payoff_unlock",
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
            st.success("The full schedule is unlocked on this account.")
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
        "plans": "My plans",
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
    st.sidebar.caption("Independent payoff worksheet")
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
        with st.sidebar.expander("Log in to save plans"):
            render_auth(ctx, "side")


def _delete_my_data(ctx: Ctx):
    user_id = st.session_state.get("user_id")
    if not user_id:
        return
    try:
        ctx.supabase.table("payoff_plans").delete().eq("user_id", user_id).execute()
        if ctx.local_sandbox:
            ctx.supabase.table("unlocks").delete().eq("user_id", user_id).eq("product", PRODUCT).execute()
        else:
            ctx.supabase.rpc("delete_my_debt_payoff_unlock", {}).execute()
    except Exception as exc:
        st.error(f"Could not delete saved rows: {exc}")
        return
    _sign_out(ctx)
    st.session_state["_delete_note"] = (
        "Saved plans and the unlock record for this app were removed. "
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
    if col2.button("Try the sample balances"):
        _sample_into_state("TX")
        st.session_state.show_results = True
        _go("Run the numbers")
        st.rerun()


def _debt_row(index: int):
    c1, c2, c3, c4 = st.columns(4)
    c1.text_input("Nickname", key=f"debt_{index}_name", max_chars=40, placeholder="Rewards card")
    c2.number_input("Balance ($)", min_value=0.0, max_value=2_000_000.0, step=100.0, key=f"debt_{index}_balance")
    c3.number_input("APR (%)", min_value=0.0, max_value=99.99, step=0.01, key=f"debt_{index}_apr", format="%.2f")
    c4.number_input("Minimum ($)", min_value=0.0, max_value=100_000.0, step=5.0, key=f"debt_{index}_minimum")


def _entry():
    _rules()
    st.markdown("## Your balances")
    st.caption(
        "Use a nickname for each balance. About a minute. "
        "Don't enter a card number, account number, Social Security number, or a creditor login."
    )
    c1, c2, c3 = st.columns(3)
    c1.selectbox("State of residence", STATE_LABELS, key="residence")
    c2.selectbox("First payment month", MONTH_LABELS, key="start_month_name")
    c3.number_input("First payment year", min_value=2024, max_value=2100, step=1, key="start_year")
    st.number_input(
        "Extra amount each month, on top of the minimums ($)",
        min_value=0.0,
        max_value=100_000.0,
        step=25.0,
        key="extra_payment",
        help="Used on the avalanche and snowball paths. Minimum only ignores it, so you can see the baseline.",
    )
    for index in range(3):
        _debt_row(index)
    st.checkbox("I have more than three balances", key="show_more")
    if st.session_state.show_more:
        for index in range(3, 6):
            _debt_row(index)
    if st.button("See my payoff preview", type="primary"):
        comparison = _comparison_from_state()
        if not comparison.ok:
            for error in comparison.errors:
                st.error(error)
        else:
            st.session_state.show_results = True
            st.rerun()


def _interest_chart(comparison):
    names = []
    values = []
    colors = []
    palette = {"avalanche": "#1C2430", "snowball": "#C2412F", "minimum": "#8A8175"}
    for method in ("avalanche", "snowball", "minimum"):
        result = comparison.methods[method]
        if not result.pays_off:
            continue
        names.append(METHOD_LABELS[method])
        values.append(float(result.total_interest))
        colors.append(palette[method])
    if not names:
        st.caption("None of the three paths clears these balances, so there is no interest total to chart.")
        return
    fig = go.Figure(go.Bar(x=names, y=values, marker_color=colors, text=[f"${value:,.0f}" for value in values], textposition="outside"))
    fig.update_layout(
        height=320,
        margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Interest over the life of the path",
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _balance_chart(result):
    fig = go.Figure(
        go.Scatter(
            x=[row.index for row in result.schedule],
            y=[float(row.balance) for row in result.schedule],
            mode="lines",
            line=dict(color="#1C2430", width=3),
            fill="tozeroy",
            fillcolor="rgba(28,36,48,0.08)",
        )
    )
    fig.update_layout(
        height=320,
        margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Month",
        yaxis_title="Balance still open",
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _reading(comparison) -> str:
    focus = comparison.focus_result()
    if focus is None:
        return (
            "Under these payments, neither avalanche nor snowball clears every balance. "
            "The usual reason is a minimum below that balance's interest, with too little extra to catch up."
        )
    label = METHOD_LABELS[focus.method]
    text = (
        f"On these numbers, {label.lower()} clears the balances in {duration_label(focus.months)} "
        f"and charges {_money(focus.total_interest)} of interest."
    )
    saved = interest_saved(comparison, focus.method)
    if saved is not None:
        text += f" That is {_money(saved)} less interest than paying the minimums and not rolling them."
    elif not comparison.methods["minimum"].pays_off:
        text += " Paying only the minimums does not clear the balances within 50 years."
    return text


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
        st.markdown("**Create an account or log in so the schedule stays unlocked. No subscription.**")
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


def _results(ctx: Ctx):
    comparison = _comparison_from_state()
    if not comparison.ok:
        for error in comparison.errors:
            st.error(error)
        if st.button("Edit balances"):
            st.session_state.show_results = False
            st.rerun()
        return
    unlocked = unlock_is_active(st.session_state.get("unlock_row"))
    focus = comparison.focus_result()
    st.markdown("## Payoff preview")
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    _rules()
    _full_disclaimer()
    st.write(_reading(comparison))
    if focus is None:
        c1, c2, c3 = st.columns(3)
        c1.markdown("<div class='card'>Avalanche<p class='big coral'>Doesn't clear</p></div>", unsafe_allow_html=True)
        c2.markdown("<div class='card'>Snowball<p class='big coral'>Doesn't clear</p></div>", unsafe_allow_html=True)
        c3.markdown("<div class='card'>Minimum only<p class='big coral'>Doesn't clear</p></div>", unsafe_allow_html=True)
    else:
        saved = interest_saved(comparison, focus.method)
        c1, c2, c3 = st.columns(3)
        c1.markdown(
            f"<div class='card'>{html.escape(METHOD_LABELS[focus.method])}<p class='big'>{html.escape(duration_label(focus.months))}</p>"
            "<small>lower interest of the two rollover paths</small></div>",
            unsafe_allow_html=True,
        )
        c2.markdown(
            f"<div class='card'>Interest on that path<p class='big'>{_money(focus.total_interest)}</p>"
            f"<small>through {html.escape(month_label(focus.payoff_year, focus.payoff_month))}</small></div>",
            unsafe_allow_html=True,
        )
        saved_text = _money(saved) if saved is not None else "n/a"
        c3.markdown(
            f"<div class='card'>Less interest than minimum only<p class='big mint'>{saved_text}</p>"
            "<small>when both paths clear the balances</small></div>",
            unsafe_allow_html=True,
        )
    st.markdown("### Interest by path")
    _interest_chart(comparison)
    short = comparison.methods["avalanche"].shortfalls
    if short:
        st.warning(
            "The minimum is below the first month of interest for: "
            + ", ".join(short)
            + ". That balance grows until a larger payment reaches it."
        )
    if unlocked:
        _paid_report(comparison)
    else:
        st.markdown("### Free preview")
        if focus and focus.schedule:
            first = focus.schedule[0]
            st.caption(f"First month on the {METHOD_LABELS[focus.method].lower()} path:")
            st.markdown(
                f"<div class='line'><b>{html.escape(month_label(first.year, first.month))}</b>"
                f"<span class='amt'>{_money(first.balance)} left</span><br>"
                f"Payment {_money(first.payment)}, of which {_money(first.interest)} is interest.</div>",
                unsafe_allow_html=True,
            )
            if len(focus.schedule) > 1:
                st.markdown(
                    "<div class='line blur-target'><span class='amt'>$•••</span><b>Later months</b><br>"
                    "Payment, interest, and the balance that reaches zero</div>",
                    unsafe_allow_html=True,
                )
        st.markdown(
            "<div class='lock'><b>Full schedule — one-time $" + str(PRICE_DOLLARS) + "</b><ul>"
            "<li>All three paths, with the month each one finishes and the order balances reach zero</li>"
            "<li>A month-by-month table for the lower-interest rollover path</li>"
            "<li>The same path at $50, $100, and $200 more extra each month</li>"
            "<li>A PDF you can keep with the worksheet</li></ul>"
            "No subscription. The math does not change a credit report, and we don't contact any creditor.</div>",
            unsafe_allow_html=True,
        )
        with st.expander(UNLOCK_BUTTON, expanded=bool(st.session_state.get("agreed_terms"))):
            _checkout_panel(ctx, comparison.plan.state)
    _save_panel(ctx, comparison)
    if st.button("Edit balances"):
        st.session_state.show_results = False
        st.rerun()


def _paid_report(comparison):
    st.success("Full schedule unlocked.")
    focus = comparison.focus_result()
    st.markdown("### All three paths")
    rows = []
    for method in ("avalanche", "snowball", "minimum"):
        result = comparison.methods[method]
        rows.append(
            {
                "Path": METHOD_LABELS[method],
                "Clears the balances": "Yes" if result.pays_off else "No",
                "Time": duration_label(result.months),
                "Interest": _money(result.total_interest) if result.pays_off else "—",
                "Through": month_label(result.payoff_year, result.payoff_month) if result.pays_off else "—",
                "Order": ", ".join(result.payoff_order) if result.payoff_order else "—",
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    if focus is None:
        st.info("Raise a minimum or the extra amount, then run the preview again. This page can't build a payoff date from a payment that never catches the interest.")
        return
    st.markdown(f"### Balance still open — {METHOD_LABELS[focus.method]}")
    _balance_chart(focus)
    st.markdown("### If the extra amount were higher")
    st.caption(f"Same {METHOD_LABELS[focus.method].lower()} order. This is arithmetic, not a suggestion to pay more than you can afford.")
    extra_rows = []
    for row in extra_scenarios(comparison.plan, focus.method):
        extra_rows.append(
            {
                "Extra each month": _money(row["extra"]),
                "Time": duration_label(row["months"]),
                "Interest": _money(row["interest"]) if row["pays_off"] else "Does not clear",
                "Through": month_label(row["payoff_year"], row["payoff_month"]) if row["pays_off"] else "—",
            }
        )
    st.dataframe(pd.DataFrame(extra_rows), hide_index=True, width="stretch")
    st.markdown("### Month by month")
    schedule_rows = [
        {
            "Month": month_label(row.year, row.month),
            "Payment": _money(row.payment),
            "Interest": _money(row.interest),
            "Principal": _money(row.principal),
            "Balance left": _money(row.balance),
            "Reaches zero": ", ".join(row.cleared),
        }
        for row in focus.schedule
    ]
    frame = pd.DataFrame(schedule_rows)
    st.dataframe(frame, hide_index=True, width="stretch", height=360)
    st.download_button(
        "Download schedule (CSV)",
        frame.to_csv(index=False).encode("utf-8"),
        file_name="debt-payoff-schedule.csv",
        mime="text/csv",
    )
    try:
        st.download_button(
            "Download the plan (PDF)",
            build_report_pdf(comparison),
            file_name="debt-payoff-planner.pdf",
            mime="application/pdf",
        )
    except Exception:
        st.caption("The PDF could not be built for this plan.")
    st.markdown("### Check these before you rely on the schedule")
    for question in QUESTIONS:
        st.markdown(f"- {question}")


def _save_panel(ctx: Ctx, comparison):
    if not st.session_state.get("user_logged_in"):
        return
    with st.expander("Save this plan"):
        name = st.text_input("Name", key="save_name")
        if st.button("Save plan"):
            try:
                ctx.supabase.table("payoff_plans").insert(
                    plan_row(st.session_state.user_id, name, comparison, _now())
                ).execute()
                st.success("Saved.")
            except Exception as exc:
                st.error(f"Could not save: {exc}")


def _my_plans(ctx: Ctx):
    st.markdown("## My plans")
    if not st.session_state.get("user_logged_in"):
        st.info("Log in from the menu to save a plan and open it again.")
        return
    try:
        rows = ctx.supabase.table("payoff_plans").select("*").eq("user_id", st.session_state.user_id).execute().data or []
    except Exception as exc:
        st.error(f"Could not load saved plans: {exc}")
        return
    if not rows:
        st.caption("No saved plans yet.")
        return
    for row in sort_newest_first(rows):
        summary = row.get("summary") or {}
        months = summary.get("months")
        detail = duration_label(months) if months else "see the preview"
        st.markdown(
            f"<div class='line'><b>{html.escape(row.get('name') or 'Plan')}</b> · extra {_money(summary.get('extra_payment'))} · {html.escape(detail)}</div>",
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
    elif page == "My plans":
        _my_plans(ctx)
    elif page == "How the math works":
        _method()
    elif page == "Disclaimer":
        _disclaimer_page()
    elif page == "Terms":
        st.markdown(terms_markdown())
    elif page == "Privacy":
        st.markdown(privacy_markdown())
    _footer()
