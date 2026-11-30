"""Streamlit screens for Rent or Buy Check."""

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
from engine import build_comparison, housing_from_dict, housing_to_dict, make_sample, sensitivity
from report import build_report_pdf
from states import STATE_CHOICES, normalize_state
from store import comparison_row, sort_newest_first, unlock_is_active
from theme import THEME_CSS

NAV_ITEMS = ("Home", "Compare", "My comparisons", "How the math works", "Disclaimer", "Terms", "Privacy")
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


def _blank_inputs():
    return {
        "residence": CODE_TO_LABEL["TX"],
        "home_price": 0.0,
        "down_payment": 0.0,
        "annual_rate": 6.5,
        "term_years": 30,
        "monthly_rent": 0.0,
        "horizon_years": 7,
        "property_tax_annual": 0.0,
        "home_insurance_annual": 0.0,
        "maintenance_pct": 1.0,
        "hoa_monthly": 0.0,
        "closing_cost_pct": 2.0,
        "selling_cost_pct": 6.0,
        "appreciation_pct": 3.0,
        "rent_growth_pct": 3.0,
        "renter_insurance_annual": 0.0,
        "investment_return_pct": 5.0,
        "pmi_monthly": 0.0,
        "save_name": "My comparison",
    }


def _init():
    defaults = {
        "nav": "Home",
        "show_results": False,
        "user_logged_in": False,
        "user_email": None,
        "user_id": None,
        "unlock_row": None,
    }
    defaults.update(_blank_inputs())
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _apply_plan_to_state(plan):
    st.session_state.residence = CODE_TO_LABEL.get(normalize_state(plan.state) or "TX", CODE_TO_LABEL["TX"])
    for key, value in housing_to_dict(plan).items():
        if key == "state":
            continue
        if key in ("term_years", "horizon_years"):
            st.session_state[key] = int(value)
        else:
            st.session_state[key] = float(value)


def _sample_into_state(state: str = "TX"):
    _apply_plan_to_state(make_sample(state))
    st.session_state.save_name = "Sample comparison"


def _raw_from_state() -> dict:
    raw = {
        "state": LABEL_TO_CODE.get(st.session_state.residence, ""),
        "home_price": st.session_state.home_price,
        "down_payment": st.session_state.down_payment,
        "annual_rate": st.session_state.annual_rate,
        "term_years": int(st.session_state.term_years),
        "monthly_rent": st.session_state.monthly_rent,
        "horizon_years": int(st.session_state.horizon_years),
        "property_tax_annual": st.session_state.property_tax_annual,
        "home_insurance_annual": st.session_state.home_insurance_annual,
        "maintenance_pct": st.session_state.maintenance_pct,
        "hoa_monthly": st.session_state.hoa_monthly,
        "closing_cost_pct": st.session_state.closing_cost_pct,
        "selling_cost_pct": st.session_state.selling_cost_pct,
        "appreciation_pct": st.session_state.appreciation_pct,
        "rent_growth_pct": st.session_state.rent_growth_pct,
        "renter_insurance_annual": st.session_state.renter_insurance_annual,
        "investment_return_pct": st.session_state.investment_return_pct,
        "pmi_monthly": st.session_state.pmi_monthly,
    }
    return raw


def _result_from_state():
    return build_comparison(_raw_from_state())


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
            "record_rent_or_buy_unlock",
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
            st.success("The full comparison is unlocked on this account.")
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
        "compare": "Compare",
        "terms": "Terms",
        "privacy": "Privacy",
        "method": "How the math works",
        "disclaimer": "Disclaimer",
        "saved": "My comparisons",
    }
    if sample or view == "compare":
        _sample_into_state(state)
        st.session_state.show_results = view != "compare"
    if view in nav_for_view:
        st.session_state.nav = nav_for_view[view]
    elif sample:
        st.session_state.nav = "Compare"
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
    st.sidebar.caption("Independent housing worksheet")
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
        ctx.supabase.table("housing_comparisons").delete().eq("user_id", user_id).execute()
        if ctx.local_sandbox:
            ctx.supabase.table("unlocks").delete().eq("user_id", user_id).eq("product", PRODUCT).execute()
        else:
            ctx.supabase.rpc("delete_my_rent_or_buy_unlock", {}).execute()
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
        _go("Compare")
        st.rerun()
    if col2.button("Try the sample numbers"):
        _sample_into_state("TX")
        st.session_state.show_results = True
        _go("Compare")
        st.rerun()


def _entry():
    _rules()
    st.markdown("## The two paths")
    st.caption(
        "Use figures you would actually face. Don't enter a street address, a Social Security number, "
        "or a lender login. Your state is stored with the scenario and is not used to estimate taxes."
    )
    st.selectbox("State of residence", STATE_LABELS, key="residence")
    c1, c2, c3 = st.columns(3)
    c1.number_input("Home price ($)", min_value=0.0, step=5000.0, key="home_price")
    c2.number_input("Down payment ($)", min_value=0.0, step=1000.0, key="down_payment")
    c3.number_input("Mortgage rate (%)", min_value=0.0, max_value=20.0, step=0.05, format="%.2f", key="annual_rate")
    c1, c2, c3 = st.columns(3)
    c1.number_input("Loan term (years)", min_value=1, max_value=40, step=1, key="term_years")
    c2.number_input("Monthly rent ($)", min_value=0.0, step=50.0, key="monthly_rent")
    c3.number_input("Years you might stay", min_value=1, max_value=40, step=1, key="horizon_years")
    with st.expander("Assumptions you can edit", expanded=True):
        st.caption(
            "Maintenance starts at 1% of the price. Closing costs start at 2%. Selling costs start at 6% "
            "and are negotiable. Appreciation, rent growth, and the return on cash you don't spend on the house "
            "start at common placeholders. Change them."
        )
        c1, c2, c3 = st.columns(3)
        c1.number_input("Year-1 property tax ($)", min_value=0.0, step=100.0, key="property_tax_annual")
        c2.number_input("Year-1 home insurance ($)", min_value=0.0, step=50.0, key="home_insurance_annual")
        c3.number_input("Maintenance (% of value / year)", min_value=0.0, max_value=10.0, step=0.1, key="maintenance_pct")
        c1, c2, c3 = st.columns(3)
        c1.number_input("HOA ($ / month)", min_value=0.0, step=25.0, key="hoa_monthly")
        c2.number_input("Closing costs (% of price)", min_value=0.0, max_value=10.0, step=0.25, key="closing_cost_pct")
        c3.number_input("Selling costs (% of sale price)", min_value=0.0, max_value=15.0, step=0.5, key="selling_cost_pct")
        c1, c2, c3 = st.columns(3)
        c1.number_input("Home appreciation (% / year)", min_value=-10.0, max_value=20.0, step=0.5, key="appreciation_pct")
        c2.number_input("Rent growth (% / year)", min_value=-10.0, max_value=20.0, step=0.5, key="rent_growth_pct")
        c3.number_input("Return on invested cash (% / year)", min_value=0.0, max_value=15.0, step=0.5, key="investment_return_pct")
        c1, c2 = st.columns(2)
        c1.number_input("Renter insurance ($ / year)", min_value=0.0, step=20.0, key="renter_insurance_annual")
        c2.number_input("Mortgage insurance, PMI ($ / month)", min_value=0.0, step=25.0, key="pmi_monthly")
        st.caption(
            "Leave PMI at $0 when the down payment is 20% or more. Under 20%, type the monthly amount a lender quoted. "
            "This worksheet stops that charge once the estimated balance is at or below 80% of the purchase price. "
            "FHA loans follow different rules."
        )
    if st.button("See the free comparison", type="primary"):
        result = _result_from_state()
        if not result.ok:
            for error in result.errors:
                st.error(error)
        else:
            st.session_state.show_results = True
            st.rerun()


def _reading(result) -> str:
    years = result.plan.horizon_years
    gap = result.wealth_gap
    if gap > 0:
        lead = f"After {years} years, owning finishes ahead by {_money(gap)} under these assumptions."
    elif gap < 0:
        lead = f"After {years} years, renting finishes ahead by {_money(abs(gap))} under these assumptions."
    else:
        lead = f"After {years} years, the two paths finish even under these assumptions."
    if result.break_even_year:
        lead += f" Owning is ahead from year {result.break_even_year} if the home is sold that year."
    else:
        lead += f" Owning is still behind after year {years} if the home is sold then."
    lead += " Ahead means estimated wealth after a sale, not a recommendation."
    return lead


def _wealth_chart(result):
    years = [row.year for row in result.years]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=years, y=[float(row.owner_wealth) for row in result.years], name="Owning, if sold", line=dict(color="#1C2430", width=3)))
    fig.add_trace(go.Scatter(x=years, y=[float(row.renter_wealth) for row in result.years], name="Renting", line=dict(color="#C2412F", width=3)))
    fig.update_layout(
        height=340,
        margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Year",
        yaxis_title="Estimated wealth if sold that year",
        legend=dict(orientation="h"),
        font=dict(color="#1C2430"),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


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
        st.markdown("**Create an account or log in so the comparison stays unlocked. No subscription.**")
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
    result = _result_from_state()
    if not result.ok:
        for error in result.errors:
            st.error(error)
        if st.button("Edit numbers"):
            st.session_state.show_results = False
            st.rerun()
        return
    unlocked = unlock_is_active(st.session_state.get("unlock_row"))
    month = result.month_one
    st.markdown("## Rent or buy preview")
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    _rules()
    _full_disclaimer()
    st.write(_reading(result))
    c1, c2, c3 = st.columns(3)
    c1.markdown(
        f"<div class='card'>Owning, first month<p class='big'>{_money(month.owner_total)}</p>"
        "<small>mortgage, tax, insurance, maintenance, HOA, PMI</small></div>",
        unsafe_allow_html=True,
    )
    c2.markdown(
        f"<div class='card'>Renting, first month<p class='big'>{_money(month.renter_total)}</p>"
        "<small>rent plus renter insurance</small></div>",
        unsafe_allow_html=True,
    )
    gap_class = "mint" if result.wealth_gap > 0 else "coral"
    who = "Owning ahead" if result.wealth_gap > 0 else "Renting ahead" if result.wealth_gap < 0 else "Even"
    c3.markdown(
        f"<div class='card'>{who}<p class='big {gap_class}'>{_money(abs(result.wealth_gap))}</p>"
        f"<small>after {result.plan.horizon_years} years, if the home is sold</small></div>",
        unsafe_allow_html=True,
    )
    if result.break_even_year:
        st.caption(f"Under these assumptions, owning is ahead from year {result.break_even_year}.")
    else:
        st.caption(f"Under these assumptions, owning is not ahead within {result.plan.horizon_years} years.")
    if unlocked:
        _paid_report(result)
    else:
        st.markdown("### Free preview")
        st.markdown(
            f"<div class='line'><b>Cash tied up at the start</b><span class='amt'>{_money(result.upfront_cash)}</span><br>"
            f"Down payment plus closing costs. The fixed mortgage payment is {_money(result.monthly_payment)}.</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div class='line blur-target'><span class='amt'>$•••</span><b>Each later year</b><br>"
            "Home value, loan balance, and wealth if you sold that year</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div class='lock'><b>Full comparison — one-time $" + str(PRICE_DOLLARS) + "</b><ul>"
            "<li>Wealth in each year if you sell at the end of that year</li>"
            "<li>What changes if you stay 3, 5, 7, or 10 years</li>"
            "<li>What changes if appreciation or rent growth is zero, or two points higher</li>"
            "<li>The first month split into principal and interest, tax, insurance, maintenance, HOA, and PMI</li>"
            "<li>A PDF of the same worksheet</li></ul>"
            "No subscription. This is not a mortgage offer and not a recommendation.</div>",
            unsafe_allow_html=True,
        )
        with st.expander(UNLOCK_BUTTON, expanded=bool(st.session_state.get("agreed_terms"))):
            _checkout_panel(ctx, result.plan.state)
    _save_panel(ctx, result)
    if st.button("Edit numbers"):
        st.session_state.show_results = False
        st.rerun()


def _paid_report(result):
    st.success("Full comparison unlocked.")
    month = result.month_one
    st.markdown("### What the first month contains")
    split = pd.DataFrame(
        [
            {"Piece": "Principal and interest", "Owning": _money(month.principal_and_interest), "Renting": "—"},
            {"Piece": "Property tax", "Owning": _money(month.property_tax), "Renting": "—"},
            {"Piece": "Insurance", "Owning": _money(month.insurance), "Renting": _money(month.renter_insurance)},
            {"Piece": "Maintenance", "Owning": _money(month.maintenance), "Renting": "—"},
            {"Piece": "HOA", "Owning": _money(month.hoa), "Renting": "—"},
            {"Piece": "PMI", "Owning": _money(month.pmi), "Renting": "—"},
            {"Piece": "Rent", "Owning": "—", "Renting": _money(month.rent)},
            {"Piece": "Total", "Owning": _money(month.owner_total), "Renting": _money(month.renter_total)},
        ]
    )
    st.dataframe(split, hide_index=True, width="stretch")
    st.caption(
        f"Loan amount {_money(result.loan_amount)}. Fixed payment {_money(result.monthly_payment)}. "
        f"Cash at the start {_money(result.upfront_cash)}."
    )
    if result.pmi_months:
        st.caption(
            f"PMI is charged for {result.pmi_months} months in this worksheet, then the estimated balance "
            "is at or below 80% of the purchase price. Confirm that with the lender. FHA loans differ."
        )
    elif result.plan.pmi_monthly > 0:
        st.caption("A PMI amount was typed, and the starting balance is already at or below 80% of the price, so it is not charged.")
    st.markdown("### If you sold at the end of each year")
    _wealth_chart(result)
    year_rows = [
        {
            "Year": row.year,
            "Owner wealth": _money(row.owner_wealth),
            "Renter wealth": _money(row.renter_wealth),
            "Gap (owner minus renter)": _money(row.wealth_gap),
            "Home value": _money(row.home_value),
            "Loan balance": _money(row.mortgage_balance),
        }
        for row in result.years
    ]
    years = pd.DataFrame(year_rows)
    st.dataframe(years, hide_index=True, width="stretch", height=320)
    tables = sensitivity(result.plan)
    st.markdown("### What if you stayed a different number of years")
    st.caption("Same other assumptions. A different horizon is not a suggestion to move.")
    horizon_rows = []
    for row in tables["horizons"]:
        horizon_rows.append(
            {
                "Years": row["years"],
                "Gap (owner minus renter)": _money(row["gap"]),
                "Owning ahead from": row["break_even"] if row["break_even"] else "Not in this stay",
            }
        )
    st.dataframe(pd.DataFrame(horizon_rows), hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Home appreciation**")
        st.dataframe(
            pd.DataFrame(
                [{"Rate": f"{row['rate']}%", "Gap": _money(row["gap"]), "Your input": "Yes" if row["yours"] else ""} for row in tables["appreciation"]]
            ),
            hide_index=True,
            width="stretch",
        )
    with c2:
        st.markdown("**Rent growth**")
        st.dataframe(
            pd.DataFrame(
                [{"Rate": f"{row['rate']}%", "Gap": _money(row["gap"]), "Your input": "Yes" if row["yours"] else ""} for row in tables["rent_growth"]]
            ),
            hide_index=True,
            width="stretch",
        )
    st.download_button(
        "Download year table (CSV)",
        years.to_csv(index=False).encode("utf-8"),
        file_name="rent-or-buy-years.csv",
        mime="text/csv",
    )
    try:
        st.download_button(
            "Download the comparison (PDF)",
            build_report_pdf(result),
            file_name="rent-or-buy-check.pdf",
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
                ctx.supabase.table("housing_comparisons").insert(
                    comparison_row(st.session_state.user_id, name, result, _now())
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
        rows = ctx.supabase.table("housing_comparisons").select("*").eq("user_id", st.session_state.user_id).execute().data or []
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
            f"price {_money(summary.get('home_price'))} · rent {_money(summary.get('monthly_rent'))}</div>",
            unsafe_allow_html=True,
        )
        if st.button("Open", key=f"open_{row.get('id')}"):
            _apply_plan_to_state(housing_from_dict(row.get("inputs") or {}))
            st.session_state.show_results = True
            _go("Compare")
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
    elif page == "Compare":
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
