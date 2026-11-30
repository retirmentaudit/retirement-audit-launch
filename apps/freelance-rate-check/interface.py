"""Streamlit screens for Freelance Rate Check."""

from __future__ import annotations

import csv
import html
import io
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
from engine import FIGURES_YEAR, WAGE_BASE_2026, build, make_sample, plan_from_dict, rate_sentence
from report import build_report_pdf
from states import STATE_CHOICES, normalize_state
from store import scenario_row, sort_newest_first, unlock_is_active
from theme import THEME_CSS

NAV_ITEMS = ("Home", "Run the numbers", "My comparisons", "How the math works", "Disclaimer", "Terms", "Privacy")
STATE_LABELS = tuple(f"{name} ({code})" for name, code in STATE_CHOICES)
LABEL_TO_CODE = {f"{name} ({code})": code for name, code in STATE_CHOICES}
CODE_TO_LABEL = {code: label for label, code in LABEL_TO_CODE.items()}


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
        "salary": 0.0,
        "job_health": 0.0,
        "job_costs": 0.0,
        "expenses": 0.0,
        "freelance_health": 0.0,
        "hours_per_week": 22,
        "weeks": 44,
        "tax_percent": 22,
        "wage_base": float(WAGE_BASE_2026),
        "current_rate": 0.0,
        "save_name": "My rate check",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _sample_into_state(state: str = "TX"):
    plan = make_sample(state)
    st.session_state.residence = CODE_TO_LABEL.get(plan.state, CODE_TO_LABEL["TX"])
    st.session_state.salary = float(plan.salary)
    st.session_state.job_health = float(plan.job_health)
    st.session_state.job_costs = float(plan.job_costs)
    st.session_state.expenses = float(plan.expenses)
    st.session_state.freelance_health = float(plan.freelance_health)
    st.session_state.hours_per_week = int(plan.hours_per_week)
    st.session_state.weeks = int(plan.weeks)
    st.session_state.tax_percent = int(plan.tax_percent)
    st.session_state.wage_base = float(plan.wage_base)
    st.session_state.current_rate = float(plan.current_rate)
    st.session_state.save_name = "Sample rate"


def _raw_from_state() -> dict:
    return {
        "state": LABEL_TO_CODE.get(st.session_state.residence, ""),
        "salary": st.session_state.salary,
        "job_health": st.session_state.job_health,
        "job_costs": st.session_state.job_costs,
        "expenses": st.session_state.expenses,
        "freelance_health": st.session_state.freelance_health,
        "hours_per_week": int(st.session_state.hours_per_week),
        "weeks": int(st.session_state.weeks),
        "tax_percent": int(st.session_state.tax_percent),
        "wage_base": st.session_state.wage_base,
        "current_rate": st.session_state.current_rate,
    }


def _result_from_state():
    return build(_raw_from_state())


def _load_plan(payload: dict):
    plan = plan_from_dict(payload)
    st.session_state.residence = CODE_TO_LABEL.get(normalize_state(plan.state) or "TX", CODE_TO_LABEL["TX"])
    st.session_state.salary = float(plan.salary)
    st.session_state.job_health = float(plan.job_health)
    st.session_state.job_costs = float(plan.job_costs)
    st.session_state.expenses = float(plan.expenses)
    st.session_state.freelance_health = float(plan.freelance_health)
    st.session_state.hours_per_week = int(plan.hours_per_week)
    st.session_state.weeks = int(plan.weeks)
    st.session_state.tax_percent = int(plan.tax_percent)
    st.session_state.wage_base = float(plan.wage_base)
    st.session_state.current_rate = float(plan.current_rate)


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
            "record_freelance_rate_unlock",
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
    st.sidebar.caption("Independent rate worksheet")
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
        with st.sidebar.expander("Log in to save checks"):
            render_auth(ctx, "side")


def _delete_my_data(ctx: Ctx):
    user_id = st.session_state.get("user_id")
    if not user_id:
        return
    try:
        ctx.supabase.table("freelance_rate_scenarios").delete().eq("user_id", user_id).execute()
        if ctx.local_sandbox:
            ctx.supabase.table("unlocks").delete().eq("user_id", user_id).eq("product", PRODUCT).execute()
        else:
            ctx.supabase.rpc("delete_my_freelance_rate_unlock", {}).execute()
    except Exception as exc:
        st.error(f"Could not delete saved rows: {exc}")
        return
    _sign_out(ctx)
    st.session_state["_delete_note"] = (
        "Saved checks and the unlock record for this app were removed. "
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
    if col2.button("Try the sample salary"):
        _sample_into_state("TX")
        st.session_state.show_results = True
        _go("Run the numbers")
        st.rerun()


def _entry():
    _rules()
    st.markdown("## A salary, and the hours you can bill")
    st.caption(
        "About a minute. The set-aside percent is yours to change. "
        "Don't enter a Social Security number, an EIN, or a client name."
    )
    st.selectbox("State of residence", STATE_LABELS, key="residence")
    left, right = st.columns(2)
    left.number_input("Gross salary to compare ($ per year)", min_value=0.0, max_value=5_000_000.0, step=1000.0, key="salary")
    right.number_input(
        "Income-tax set-aside (%)",
        min_value=0,
        max_value=60,
        step=1,
        key="tax_percent",
        help="You choose this. It is not a tax bracket. The same percent is used on the salary and on freelance profit.",
    )
    left2, right2 = st.columns(2)
    left2.number_input("Billable hours per week", min_value=1, max_value=80, step=1, key="hours_per_week")
    right2.number_input("Billable weeks per year", min_value=1, max_value=52, step=1, key="weeks")
    left3, right3 = st.columns(2)
    left3.number_input("Health premium you pay as an employee ($ per year)", min_value=0.0, max_value=5_000_000.0, step=100.0, key="job_health")
    right3.number_input("Other costs of that job ($ per year)", min_value=0.0, max_value=5_000_000.0, step=100.0, key="job_costs", help="Commute, parking, or other costs you pay because of the job.")
    left4, right4 = st.columns(2)
    left4.number_input("Health premium you would pay yourself ($ per year)", min_value=0.0, max_value=5_000_000.0, step=100.0, key="freelance_health")
    right4.number_input("Other business expenses ($ per year)", min_value=0.0, max_value=5_000_000.0, step=100.0, key="expenses")
    st.number_input(
        "Hourly rate you charge now ($ , or 0 if you do not have one)",
        min_value=0.0,
        max_value=10_000.0,
        step=5.0,
        key="current_rate",
    )
    with st.expander(f"Wage base (default is the {FIGURES_YEAR} published figure)"):
        st.caption(
            "Social Security tax stops at this amount. Medicare does not. "
            f"The {FIGURES_YEAR} figure is ${WAGE_BASE_2026:,.0f}. Employee shares are 6.2% and 1.45%. "
            "Self-employment shares are 12.4% and 2.9%, applied after multiplying profit by 92.35%. Those shares are not editable."
        )
        st.number_input("Social Security wage base ($)", min_value=1.0, max_value=5_000_000.0, step=100.0, key="wage_base")
    if st.button("See my rate preview", type="primary"):
        result = _result_from_state()
        if not result.ok:
            for error in result.errors:
                st.error(error)
        else:
            st.session_state.show_results = True
            st.rerun()


def _leftover_chart(result):
    names = ["Salary leftover", "At the solved rate"]
    values = [float(result.wage.spendable), float(result.solved.spendable)]
    colors = ["#8A8175", "#1C2430"]
    if result.current is not None:
        names.append(f"At {_money(result.current.rate)} an hour")
        values.append(float(result.current.spendable))
        colors.append("#C2412F")
    fig = go.Figure(go.Bar(x=names, y=values, marker_color=colors, text=[_money(v) for v in values], textposition="outside"))
    top = max(values) if values else 1
    fig.update_layout(
        height=340,
        margin=dict(l=8, r=8, t=28, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Leftover after the percents on this page",
        yaxis_range=[0, top * 1.28 if top > 0 else 1],
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _current_sentence(result) -> str:
    if result.current is None or result.wage is None:
        return "No current hourly rate was entered."
    gap = result.wage.spendable - result.current.spendable
    rate = _money(result.current.rate)
    left = _money(result.current.spendable)
    if gap > 0:
        return f"At {rate} an hour the leftover is {left}, which is {_money(gap)} less than the salary."
    if gap < 0:
        return f"At {rate} an hour the leftover is {left}, which is {_money(-gap)} more than the salary."
    return f"At {rate} an hour the leftover matches the salary."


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
        if st.button("Edit the numbers"):
            st.session_state.show_results = False
            st.rerun()
        return
    unlocked = unlock_is_active(st.session_state.get("unlock_row"))
    st.markdown("## Rate preview")
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    _rules()
    _full_disclaimer()
    st.write(rate_sentence(result))
    st.caption(
        f"Set-aside {result.plan.tax_percent}% on both sides. Wage base used: {_money(result.plan.wage_base)}. "
        f"The {FIGURES_YEAR} shares are in How the math works. This is not a tax return."
    )
    st.write(_current_sentence(result))
    c1, c2, c3 = st.columns(3)
    with c1:
        _card("Hourly rate", _money(result.solved.rate), f"{result.solved.hours} billable hours")
    with c2:
        _card("Salary leftover", _money(result.wage.spendable), "After the employee shares and your percent")
    with c3:
        _card("Billings at that rate", _money(result.solved.billings), "Before expenses, health, and the tax lines")
    st.markdown("### Leftover")
    _leftover_chart(result)
    if unlocked:
        _paid_report(result)
    else:
        st.markdown("### Free preview")
        st.markdown(
            f"<div class='line'><b>Solved rate</b><span class='amt'>{_money(result.solved.rate)}</span><br>"
            f"Leaves {_money(result.solved.spendable)}, next to the salary leftover of {_money(result.wage.spendable)}.</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div class='line blur-target'><span class='amt'>$•••</span><b>Self-employment tax and the set-aside</b><br>"
            "The line-by-line split, and what the rate does if the hours change</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div class='lock'><b>{html.escape(LOCK_TITLE)}</b><ul>"
            "<li>Salary and freelance lines, including Social Security, Medicare, and the set-aside</li>"
            "<li>The rate with fewer hours, fewer weeks, higher expenses, or a different percent</li>"
            "<li>An even monthly and quarterly split of this worksheet's set-aside</li>"
            "<li>A CSV and a PDF you can keep with the worksheet</li></ul>"
            "No subscription. This is not a tax return and it does not tell you to leave a job.</div>",
            unsafe_allow_html=True,
        )
        with st.expander(UNLOCK_BUTTON, expanded=bool(st.session_state.get("agreed_terms"))):
            _checkout_panel(ctx, result.plan.state)
    _save_panel(ctx, result)
    if st.button("Edit the numbers"):
        st.session_state.show_results = False
        st.rerun()


def _statement_frame(result) -> pd.DataFrame:
    wage = result.wage
    solved = result.solved
    rows = [
        {"Side": "Salary", "Line": "Gross salary", "Amount": _money(wage.salary)},
        {"Side": "Salary", "Line": "Social Security", "Amount": _money(wage.social_security)},
        {"Side": "Salary", "Line": "Medicare", "Amount": _money(wage.medicare)},
        {"Side": "Salary", "Line": "Income-tax set-aside", "Amount": _money(wage.income_set_aside)},
        {"Side": "Salary", "Line": "Health premium you pay", "Amount": _money(wage.health)},
        {"Side": "Salary", "Line": "Other job costs", "Amount": _money(wage.job_costs)},
        {"Side": "Salary", "Line": "Leftover", "Amount": _money(wage.spendable)},
        {"Side": "Freelance", "Line": "Hourly rate", "Amount": _money(solved.rate)},
        {"Side": "Freelance", "Line": "Billings", "Amount": _money(solved.billings)},
        {"Side": "Freelance", "Line": "Business expenses", "Amount": _money(solved.expenses)},
        {"Side": "Freelance", "Line": "Health premium you would pay", "Amount": _money(solved.health)},
        {"Side": "Freelance", "Line": "Profit", "Amount": _money(solved.profit)},
        {"Side": "Freelance", "Line": "Social Security", "Amount": _money(solved.social_security)},
        {"Side": "Freelance", "Line": "Medicare", "Amount": _money(solved.medicare)},
        {"Side": "Freelance", "Line": "Self-employment tax", "Amount": _money(solved.se_tax)},
        {"Side": "Freelance", "Line": "Half subtracted before the set-aside", "Amount": _money(solved.half_se)},
        {"Side": "Freelance", "Line": "Income-tax set-aside", "Amount": _money(solved.income_set_aside)},
        {"Side": "Freelance", "Line": "Leftover", "Amount": _money(solved.spendable)},
    ]
    return pd.DataFrame(rows)


def _paid_report(result):
    st.success("Full report unlocked.")
    st.markdown("### Where the rate goes")
    st.caption("Employee FICA is not deducted before the salary set-aside. Half of self-employment tax is deducted before the freelance set-aside.")
    frame = _statement_frame(result)
    st.dataframe(frame, hide_index=True, width="stretch", height="content")
    st.markdown("### Set-aside, split evenly")
    st.caption("An even split of self-employment tax plus the income-tax set-aside on this page. Not an IRS voucher and not a due date.")
    st.write(f"{_money(result.monthly_set_aside)} a month, or {_money(result.quarterly_set_aside)} a quarter.")
    st.markdown("### If the hours or the percent change")
    st.caption(
        "A lower set-aside percent raises the salary leftover, so the matching rate can go up. "
        "The same percent is used on both sides. Fewer billable hours raise the rate."
    )
    for row in result.cases:
        st.markdown(
            f"<div class='line'><div class='line-top'><b>{html.escape(row.label)}</b>"
            f"<span class='amt'>{_money(row.rate)}</span></div>"
            f"Billings {_money(row.billings)} · {row.hours_per_week} hours a week · {row.weeks} weeks</div>",
            unsafe_allow_html=True,
        )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "line", "amount"])
    for row in frame.itertuples(index=False):
        writer.writerow(row)
    writer.writerow([])
    writer.writerow(["case", "hourly rate", "billings", "hours per week", "weeks"])
    for row in result.cases:
        writer.writerow([row.label, _money(row.rate), _money(row.billings), row.hours_per_week, row.weeks])
    st.download_button(
        "Download the worksheet (CSV)",
        buffer.getvalue().encode("utf-8"),
        file_name="freelance-rate-check.csv",
        mime="text/csv",
    )
    try:
        st.download_button(
            "Download the report (PDF)",
            build_report_pdf(result),
            file_name="freelance-rate-check.pdf",
            mime="application/pdf",
        )
    except Exception:
        st.caption("The PDF could not be built for this check.")
    st.markdown("### Check these before you rely on the rate")
    for question in QUESTIONS:
        st.markdown(f"- {question}")


def _save_panel(ctx: Ctx, result):
    if not st.session_state.get("user_logged_in"):
        return
    with st.expander("Save this check"):
        name = st.text_input("Name", key="save_name")
        if st.button("Save check"):
            try:
                ctx.supabase.table("freelance_rate_scenarios").insert(
                    scenario_row(st.session_state.user_id, name, result, _now())
                ).execute()
                st.success("Saved.")
            except Exception as exc:
                st.error(f"Could not save: {exc}")


def _my_comparisons(ctx: Ctx):
    st.markdown("## My comparisons")
    if not st.session_state.get("user_logged_in"):
        st.info("Log in from the menu to save a check and open it again.")
        return
    try:
        rows = (
            ctx.supabase.table("freelance_rate_scenarios").select("*").eq("user_id", st.session_state.user_id).execute().data
            or []
        )
    except Exception as exc:
        st.error(f"Could not load saved checks: {exc}")
        return
    if not rows:
        st.caption("No saved checks yet.")
        return
    for row in sort_newest_first(rows):
        summary = row.get("summary") or {}
        st.markdown(
            f"<div class='line'><b>{html.escape(row.get('name') or 'Rate check')}</b> · "
            f"{_money(summary.get('rate'))} an hour on a {_money(summary.get('salary'))} salary</div>",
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
    st.caption(
        f"The wage-base default is the {FIGURES_YEAR} figure from the Social Security Administration. "
        "The shares are the employee and self-employment rates described by the IRS. This page does not file a return."
    )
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
