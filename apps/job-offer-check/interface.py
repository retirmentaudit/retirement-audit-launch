"""Streamlit screens for Job Offer Check."""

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
from engine import build, gap_sentence, make_sample, plan_from_dict
from report import build_report_pdf
from states import STATE_CHOICES, normalize_state
from store import scenario_row, sort_newest_first, unlock_is_active
from theme import THEME_CSS

NAV_ITEMS = ("Home", "Run the numbers", "My comparisons", "How the math works", "Disclaimer", "Terms", "Privacy")
STATE_LABELS = tuple(f"{name} ({code})" for name, code in STATE_CHOICES)
LABEL_TO_CODE = {f"{name} ({code})": code for name, code in STATE_CHOICES}
CODE_TO_LABEL = {code: label for label, code in LABEL_TO_CODE.items()}
_ROLE_FIELDS = (
    "nickname",
    "salary",
    "bonus_percent",
    "match_rate_percent",
    "match_up_to_percent",
    "other_cash",
    "health_monthly",
    "commute_days",
    "commute_cost",
    "work_weeks",
    "hours_per_week",
    "signing_bonus",
    "signing_keep_months",
    "raise_percent",
)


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


def _blank_role(prefix: str, nickname: str) -> dict:
    return {
        f"{prefix}_nickname": nickname,
        f"{prefix}_salary": 0.0,
        f"{prefix}_bonus_percent": 0.0,
        f"{prefix}_match_rate_percent": 0.0,
        f"{prefix}_match_up_to_percent": 0.0,
        f"{prefix}_other_cash": 0.0,
        f"{prefix}_health_monthly": 0.0,
        f"{prefix}_commute_days": 0,
        f"{prefix}_commute_cost": 0.0,
        f"{prefix}_work_weeks": 48,
        f"{prefix}_hours_per_week": 40,
        f"{prefix}_signing_bonus": 0.0,
        f"{prefix}_signing_keep_months": 0,
        f"{prefix}_raise_percent": 0.0,
    }


def _init():
    defaults = {
        "nav": "Home",
        "show_results": False,
        "user_logged_in": False,
        "user_email": None,
        "user_id": None,
        "unlock_row": None,
        "residence": CODE_TO_LABEL["TX"],
        "years": 3,
        "save_name": "My offer check",
    }
    defaults.update(_blank_role("a", "Current role"))
    defaults.update(_blank_role("b", "New offer"))
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _write_role(prefix: str, role):
    st.session_state[f"{prefix}_nickname"] = role.nickname
    st.session_state[f"{prefix}_salary"] = float(role.salary)
    st.session_state[f"{prefix}_bonus_percent"] = float(role.bonus_percent)
    st.session_state[f"{prefix}_match_rate_percent"] = float(role.match_rate_percent)
    st.session_state[f"{prefix}_match_up_to_percent"] = float(role.match_up_to_percent)
    st.session_state[f"{prefix}_other_cash"] = float(role.other_cash)
    st.session_state[f"{prefix}_health_monthly"] = float(role.health_monthly)
    st.session_state[f"{prefix}_commute_days"] = int(role.commute_days)
    st.session_state[f"{prefix}_commute_cost"] = float(role.commute_cost)
    st.session_state[f"{prefix}_work_weeks"] = int(role.work_weeks)
    st.session_state[f"{prefix}_hours_per_week"] = int(role.hours_per_week)
    st.session_state[f"{prefix}_signing_bonus"] = float(role.signing_bonus)
    st.session_state[f"{prefix}_signing_keep_months"] = int(role.signing_keep_months)
    st.session_state[f"{prefix}_raise_percent"] = float(role.raise_percent)


def _sample_into_state(state: str = "TX"):
    plan = make_sample(state)
    st.session_state.residence = CODE_TO_LABEL.get(plan.state, CODE_TO_LABEL["TX"])
    st.session_state.years = plan.years
    _write_role("a", plan.role_a)
    _write_role("b", plan.role_b)
    st.session_state.save_name = "Sample offers"


def _role_raw(prefix: str) -> dict:
    return {field: st.session_state[f"{prefix}_{field}"] for field in _ROLE_FIELDS}


def _raw_from_state() -> dict:
    return {
        "state": LABEL_TO_CODE.get(st.session_state.residence, ""),
        "years": int(st.session_state.years),
        "role_a": _role_raw("a"),
        "role_b": _role_raw("b"),
    }


def _result_from_state():
    return build(_raw_from_state())


def _load_plan(payload: dict):
    plan = plan_from_dict(payload)
    st.session_state.residence = CODE_TO_LABEL.get(normalize_state(plan.state) or "TX", CODE_TO_LABEL["TX"])
    st.session_state.years = plan.years
    _write_role("a", plan.role_a)
    _write_role("b", plan.role_b)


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
            "record_job_offer_unlock",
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
    st.sidebar.caption("Independent offer worksheet")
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
        ctx.supabase.table("job_offer_comparisons").delete().eq("user_id", user_id).execute()
        if ctx.local_sandbox:
            ctx.supabase.table("unlocks").delete().eq("user_id", user_id).eq("product", PRODUCT).execute()
        else:
            ctx.supabase.rpc("delete_my_job_offer_unlock", {}).execute()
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
    if col2.button("Try the sample offers"):
        _sample_into_state("TX")
        st.session_state.show_results = True
        _go("Run the numbers")
        st.rerun()


def _role_fields(prefix: str, title: str):
    st.markdown(f"**{title}**")
    st.text_input("Nickname", key=f"{prefix}_nickname", help="A label such as Current role. Not an employer’s legal name.")
    st.number_input("Base salary ($ per year)", min_value=0.0, max_value=2_000_000.0, step=1000.0, key=f"{prefix}_salary")
    st.number_input("Expected bonus (% of that year’s salary)", min_value=0.0, max_value=100.0, step=0.5, key=f"{prefix}_bonus_percent", format="%.1f")
    st.number_input(
        "Match rate (%)",
        min_value=0.0,
        max_value=200.0,
        step=5.0,
        key=f"{prefix}_match_rate_percent",
        help="100 means dollar-for-dollar. 50 means fifty cents per dollar you contribute.",
        format="%.1f",
    )
    st.number_input(
        "Match applies up to this % of salary",
        min_value=0.0,
        max_value=100.0,
        step=0.5,
        key=f"{prefix}_match_up_to_percent",
        help="The worksheet assumes you contribute at least this much. Half of the first 6% is a rate of 50 and a cap of 6.",
        format="%.1f",
    )
    st.number_input("Other employer cash ($ per year)", min_value=0.0, max_value=500_000.0, step=100.0, key=f"{prefix}_other_cash")
    st.number_input("Health premium you pay ($ per month)", min_value=0.0, max_value=10_000.0, step=10.0, key=f"{prefix}_health_monthly")
    with st.expander("Commute, hours, signing bonus, raise"):
        st.number_input("Commute days in a typical week", min_value=0, max_value=7, step=1, key=f"{prefix}_commute_days")
        st.number_input("Cost of one commute day ($)", min_value=0.0, max_value=500.0, step=1.0, key=f"{prefix}_commute_cost")
        st.number_input("Weeks you work", min_value=1, max_value=52, step=1, key=f"{prefix}_work_weeks")
        st.number_input("Hours per week", min_value=1, max_value=80, step=1, key=f"{prefix}_hours_per_week")
        st.number_input("Signing bonus ($)", min_value=0.0, max_value=500_000.0, step=500.0, key=f"{prefix}_signing_bonus")
        st.number_input(
            "Months you must stay to keep it",
            min_value=0,
            max_value=120,
            step=1,
            key=f"{prefix}_signing_keep_months",
            help="Counted in year 1 only when the stay covers this many months. Otherwise it is left out.",
        )
        st.number_input(
            "Annual raise you want to assume (%)",
            min_value=0.0,
            max_value=20.0,
            step=0.5,
            key=f"{prefix}_raise_percent",
            help="An assumption you type. Not a promise from an employer. It compounds from the original salary.",
            format="%.1f",
        )


def _entry():
    _rules()
    st.markdown("## Two offers, in dollars you type")
    st.caption(
        "About a minute. Use a nickname, not an employer’s legal name. "
        "Don't enter a Social Security number, a home address, or a payroll password."
    )
    top_left, top_right = st.columns(2)
    top_left.selectbox("State of residence", STATE_LABELS, key="residence")
    top_right.number_input("Years you want to compare", min_value=1, max_value=15, step=1, key="years")
    left, right = st.columns(2)
    with left:
        _role_fields("a", "First offer")
    with right:
        _role_fields("b", "Second offer")
    if st.button("See my counted-pay preview", type="primary"):
        result = _result_from_state()
        if not result.ok:
            for error in result.errors:
                st.error(error)
        else:
            st.session_state.show_results = True
            st.rerun()


def _year_one_chart(result):
    fig = go.Figure(go.Bar(
        x=[result.role_a.nickname, result.role_b.nickname],
        y=[float(result.role_a.year_one.counted), float(result.role_b.year_one.counted)],
        marker_color=["#8A8175", "#1C2430"],
        text=[_money(result.role_a.year_one.counted), _money(result.role_b.year_one.counted)],
        textposition="outside",
    ))
    top = max(float(result.role_a.year_one.counted), float(result.role_b.year_one.counted))
    fig.update_layout(
        height=320,
        margin=dict(l=8, r=8, t=28, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Year 1",
        yaxis_range=[0, top * 1.28 if top else 1],
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _year_chart(result):
    years = [f"Year {row.year}" for row in result.role_a.years]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name=result.role_a.nickname,
        x=years,
        y=[float(row.counted) for row in result.role_a.years],
        marker_color="#8A8175",
    ))
    fig.add_trace(go.Bar(
        name=result.role_b.nickname,
        x=years,
        y=[float(row.counted) for row in result.role_b.years],
        marker_color="#1C2430",
    ))
    fig.update_layout(
        barmode="group",
        height=340,
        margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Counted pay",
        legend=dict(orientation="h"),
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _signing_sentence(result) -> str:
    notes = []
    for role, typed in ((result.role_a, result.plan.role_a), (result.role_b, result.plan.role_b)):
        if typed.signing_bonus <= 0:
            continue
        if role.signing_kept:
            notes.append(f"The {role.nickname} signing bonus is counted in year 1, because the stay covers {typed.signing_keep_months} months.")
        else:
            notes.append(
                f"The {role.nickname} signing bonus is not counted, because {result.plan.years} years is shorter than {typed.signing_keep_months} months."
            )
    return " ".join(notes)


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
        if st.button("Edit the offers"):
            st.session_state.show_results = False
            st.rerun()
        return
    unlocked = unlock_is_active(st.session_state.get("unlock_row"))
    st.markdown("## Counted-pay preview")
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    _rules()
    _full_disclaimer()
    gap = result.gap_year_one or Decimal("0")
    color = "mint" if gap > 0 else "coral" if gap < 0 else ""
    if gap > 0:
        year_line = f"{result.role_b.nickname} counts more in year 1"
    elif gap < 0:
        year_line = f"{result.role_a.nickname} counts more in year 1"
    else:
        year_line = "The two offers match in year 1"
    st.write(gap_sentence(result))
    signing = _signing_sentence(result)
    if signing:
        st.caption(signing)
    st.caption("Hourly is year-1 salary plus bonus, divided by hours per week times weeks worked. The match is not in that figure.")
    c1, c2, c3 = st.columns(3)
    with c1:
        _card(result.role_a.nickname, _money(result.role_a.year_one.counted), f"Year 1 · {_money(result.role_a.hourly)} an hour")
    with c2:
        _card(result.role_b.nickname, _money(result.role_b.year_one.counted), f"Year 1 · {_money(result.role_b.hourly)} an hour")
    with c3:
        _card(year_line, _money(abs(gap)), "Gap in year 1", color)
    st.markdown("### Counted pay in year 1")
    _year_one_chart(result)
    if unlocked:
        _paid_report(result)
    else:
        st.markdown("### Free preview")
        for role in (result.role_a, result.role_b):
            row = role.year_one
            st.markdown(
                f"<div class='line'><b>{html.escape(role.nickname)}</b><span class='amt'>{_money(row.counted)}</span><br>"
                f"Paycheck dollars {_money(row.paycheck)}. Match {_money(row.match)}. Other employer cash {_money(row.other_cash)}.</div>",
                unsafe_allow_html=True,
            )
        st.markdown(
            "<div class='line blur-target'><span class='amt'>$•••</span><b>Later years</b><br>"
            "Salary after the raise you typed, and the bonus and match that grow with it</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div class='lock'><b>{html.escape(LOCK_TITLE)}</b><ul>"
            "<li>Each year of the stay, with paycheck dollars kept apart from the match</li>"
            "<li>What changes if the bonus, the match, the raise, or the signing bonus is left out</li>"
            "<li>The same offers over 1 year and over 5 years</li>"
            "<li>A CSV and a PDF you can keep with the worksheet</li></ul>"
            "No subscription. This does not tell you which offer to accept.</div>",
            unsafe_allow_html=True,
        )
        with st.expander(UNLOCK_BUTTON, expanded=bool(st.session_state.get("agreed_terms"))):
            _checkout_panel(ctx, result.plan.state)
    _save_panel(ctx, result)
    if st.button("Edit the offers"):
        st.session_state.show_results = False
        st.rerun()


def _year_lines(result):
    """One block per year. Counted pay stays on the right, including on a narrow screen."""
    for role in (result.role_a, result.role_b):
        st.markdown(f"**{html.escape(role.nickname)}**")
        for row in role.years:
            parts = [
                f"Salary {_money(row.salary)}",
                f"bonus {_money(row.bonus)}",
                f"match {_money(row.match)}",
            ]
            if row.other_cash:
                parts.append(f"other cash {_money(row.other_cash)}")
            if row.signing:
                parts.append(f"signing {_money(row.signing)}")
            parts.append(f"health {_money(row.health)}")
            parts.append(f"commute {_money(row.commute)}")
            st.markdown(
                f"<div class='line'><b>Year {row.year}</b><span class='amt'>{_money(row.counted)}</span><br>"
                f"{html.escape(' · '.join(parts))}</div>",
                unsafe_allow_html=True,
            )


def _schedule_frame(result) -> pd.DataFrame:
    rows = []
    for role in (result.role_a, result.role_b):
        for row in role.years:
            rows.append({
                "Year": row.year,
                "Offer": role.nickname,
                "Salary": _money(row.salary),
                "Bonus": _money(row.bonus),
                "Retirement match": _money(row.match),
                "Other employer cash": _money(row.other_cash),
                "Signing bonus": _money(row.signing),
                "Health premiums": _money(row.health),
                "Commute": _money(row.commute),
                "Paycheck dollars": _money(row.paycheck),
                "Counted pay": _money(row.counted),
            })
    return pd.DataFrame(rows)


def _paid_report(result):
    st.success("Full report unlocked.")
    st.markdown("### Counted pay over the stay")
    _year_chart(result)
    st.markdown("### Year by year")
    st.caption("The amount on the right is counted pay. Paycheck dollars, which leave out the match and other employer cash, are in the CSV.")
    _year_lines(result)
    frame = _schedule_frame(result)
    st.markdown("### If one assumption changes")
    st.caption("The amount on the right is the second offer minus the first. Each row changes one thing.")
    for row in result.what_ifs:
        span = "1 year" if row.years == 1 else f"{row.years} years"
        st.markdown(
            f"<div class='line'><div class='line-top'><b>{html.escape(row.label)}</b>"
            f"<span class='amt'>{_money(row.gap)}</span></div>"
            f"{html.escape(span)} · {html.escape(result.role_a.nickname)} {_money(row.a_total)} · "
            f"{html.escape(result.role_b.nickname)} {_money(row.b_total)}</div>",
            unsafe_allow_html=True,
        )
    st.download_button(
        "Download the comparison (CSV)",
        frame.to_csv(index=False).encode("utf-8"),
        file_name="job-offer-comparison.csv",
        mime="text/csv",
    )
    try:
        st.download_button(
            "Download the report (PDF)",
            build_report_pdf(result),
            file_name="job-offer-check.pdf",
            mime="application/pdf",
        )
    except Exception:
        st.caption("The PDF could not be built for this comparison.")
    st.markdown("### Check these before you rely on the comparison")
    for question in QUESTIONS:
        st.markdown(f"- {question}")


def _save_panel(ctx: Ctx, result):
    if not st.session_state.get("user_logged_in"):
        return
    with st.expander("Save this comparison"):
        name = st.text_input("Name", key="save_name")
        if st.button("Save comparison"):
            try:
                ctx.supabase.table("job_offer_comparisons").insert(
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
        rows = (
            ctx.supabase.table("job_offer_comparisons").select("*").eq("user_id", st.session_state.user_id).execute().data
            or []
        )
    except Exception as exc:
        st.error(f"Could not load saved comparisons: {exc}")
        return
    if not rows:
        st.caption("No saved comparisons yet.")
        return
    for row in sort_newest_first(rows):
        summary = row.get("summary") or {}
        st.markdown(
            f"<div class='line'><b>{html.escape(row.get('name') or 'Comparison')}</b> · "
            f"{html.escape(str(summary.get('role_b') or 'Second'))} minus "
            f"{html.escape(str(summary.get('role_a') or 'First'))}: {_money(summary.get('gap_total'))}</div>",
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
    st.caption("The Bureau of Labor Statistics reports benefit costs separately from wages. This worksheet does not use those averages. Every dollar comes from what you type.")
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
