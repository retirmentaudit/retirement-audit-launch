"""Screens for Paidspan. Personal scores use the signed-in notary's jobs only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

import streamlit as st

from billing import plan_offer
from copy_text import (
    ALT_TAGLINE,
    ATTESTATION,
    AVERAGE_LABEL,
    BULLETS,
    HEADLINE,
    LANDING_STRIP,
    LOOKUP_DISCLAIMER,
    METHOD_PARAGRAPHS,
    NOT_ENOUGH,
    NOT_ENOUGH_DETAIL,
    PLAN_BUTTON,
    PLAN_CAPTION,
    POOL_EXPLANATION,
    QUIET_LINE,
    RESPONSE_SAVED,
    SHORT_DISCLAIMER,
    SIGNUP_CHECKBOX,
    TAGLINE,
    TERMS_VERSION,
    VERIFY_GATE,
    VERIFY_NOTICE,
    CONTACT_EMAIL,
    privacy_markdown,
    terms_markdown,
)
from demo import DEMO_EMAIL, DEMO_USER_ID, query_param
from pooling import PERSONAL_SCORE_LABEL, POOLING_ENABLED, SCORES_PAGE
from engine import (
    DUPLICATE_JOB_MESSAGE,
    different_fee_same_day,
    dollars_to_cents,
    duplicate_job,
    format_money,
    job_row,
    normalize_account_email,
    normalize_company_key,
    personal_stats,
    signup_block_reason,
    validate_job,
)
from store import TermsRequired, record_attempt
from store import (
    company_suggestions,
    delete_job,
    delete_my_data,
    get_my_profile,
    list_my_jobs,
    my_company_score,
    public_score,
    save_job,
    set_pool_opt_in,
    submit_paidspan_response,
)
from theme import THEME_CSS

_NAV = ["Home", "My jobs", SCORES_PAGE]
if POOLING_ENABLED:
    _NAV.extend(("Pooling", "Company response"))
_NAV.extend(("How scores work", "Terms", "Privacy"))
NAV_ITEMS = tuple(_NAV)

_VIEW_TO_NAV = {
    "home": "Home",
    "jobs": "My jobs",
    "lookup": SCORES_PAGE,
    "scores": SCORES_PAGE,
    "method": "How scores work",
    "terms": "Terms",
    "privacy": "Privacy",
}
if POOLING_ENABLED:
    _VIEW_TO_NAV["pooling"] = "Pooling"
    _VIEW_TO_NAV["response"] = "Company response"


@dataclass
class Ctx:
    supabase: object
    app_url: str
    local_sandbox: bool
    price_id: str | None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> date:
    return date.today()


def _go(page: str):
    st.session_state.nav = page
    st.session_state["_nav_request"] = page


def _consume_nav():
    requested = st.session_state.pop("_nav_request", None)
    if requested in NAV_ITEMS:
        st.session_state.nav = requested


def _init():
    st.session_state.setdefault("nav", "Home")
    st.session_state.setdefault("user_logged_in", False)
    st.session_state.setdefault("user_email", None)
    st.session_state.setdefault("user_id", None)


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


def _complete_login(response):
    user = _auth_user(response)
    if user is None:
        st.error("Login succeeded, but no account was returned.")
        return
    _remember(response)
    st.session_state.user_logged_in = True
    st.session_state.user_email = getattr(user, "email", None) or (user.get("email") if isinstance(user, dict) else None)
    st.session_state.user_id = getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)
    st.session_state.email_confirmed = _email_is_confirmed(user)
    st.rerun()


def _email_is_confirmed(user) -> bool:
    for name in ("email_confirmed_at", "confirmed_at"):
        value = user.get(name) if isinstance(user, dict) else getattr(user, name, None)
        if value:
            return True
    return False


def _sign_in(ctx: Ctx, email: str, password: str):
    if ctx.local_sandbox:
        from types import SimpleNamespace

        confirmed = None if (email or "").lower().startswith("unconfirmed") else "2026-01-01T00:00:00+00:00"
        user = SimpleNamespace(id=DEMO_USER_ID, email=email or DEMO_EMAIL, email_confirmed_at=confirmed)
        session = SimpleNamespace(access_token="demo-access", refresh_token="demo-refresh")
        return SimpleNamespace(user=user, session=session), None
    try:
        return ctx.supabase.auth.sign_in_with_password({"email": email, "password": password}), None
    except Exception as exc:
        return None, str(exc)


def _sign_up(ctx: Ctx, email: str, password: str):
    payload = {
        "email": email,
        "password": password,
        "options": {
            "data": {
                "app": "paidspan",
                "terms_accepted_at": st.session_state.get("terms_accepted_at") or _now(),
                "terms_version": st.session_state.get("terms_version") or TERMS_VERSION,
            }
        },
    }
    if ctx.local_sandbox:
        return _sign_in(ctx, email, password)
    try:
        return ctx.supabase.auth.sign_up(payload), None
    except Exception as exc:
        return None, str(exc)


def _sign_out(ctx: Ctx):
    try:
        ctx.supabase.auth.sign_out()
    except Exception:
        pass
    st.session_state.user_logged_in = False
    for key in ("user_email", "user_id", "email_confirmed", "_sb_access_token", "_sb_refresh_token", "pool_loaded_for"):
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
        st.info(VERIFY_NOTICE)
        accepted = st.checkbox(SIGNUP_CHECKBOX, key=f"{prefix}_signup_terms")
        if st.button("Create account", key=f"{prefix}_signup_button"):
            blocked = signup_block_reason(email)
            if not email or not password:
                st.error("Enter both email and password.")
            elif blocked:
                st.error(blocked)
            elif not accepted:
                st.error("Accept the Terms and Privacy Policy and confirm you are 18 or older.")
            elif not _record_attempt(ctx, "signup", email):
                return
            else:
                st.session_state.terms_accepted_at = _now()
                st.session_state.terms_version = TERMS_VERSION
                response, error = _sign_up(ctx, email.strip(), password)
                if error:
                    st.error(f"Sign up failed: {error}")
                elif _auth_user(response) is not None and not _auth_session(response):
                    st.session_state.terms_accepted_at = _now()
                    st.session_state.terms_version = TERMS_VERSION
                    st.info("Check your email and confirm the account, then log in. " + VERIFY_GATE)
                else:
                    st.session_state.terms_accepted_at = _now()
                    st.session_state.terms_version = TERMS_VERSION
                    _complete_login(response)


def _record_attempt(ctx: Ctx, action: str, email: str | None) -> bool:
    ip = "local"
    try:
        raw = getattr(st.context, "ip_address", None)
        ip = str(raw) if raw else "local"
    except Exception:
        pass
    try:
        record_attempt(
            ctx.supabase,
            action,
            ip,
            normalize_account_email(email) if email else None,
            local_sandbox=ctx.local_sandbox,
        )
    except ValueError as exc:
        st.error(str(exc))
        return False
    except Exception as exc:
        if "too many attempts" in str(exc).lower():
            st.error("Too many attempts. Wait and try again.")
            return False
        st.error(f"Could not continue: {exc}")
        return False
    return True


def _terms_form(ctx: Ctx):
    st.warning("Accept the Terms and Privacy Policy and confirm you are 18 or older to continue.")
    accepted = st.checkbox(SIGNUP_CHECKBOX, key="late_terms")
    if st.button("Continue", key="late_terms_button"):
        if not accepted:
            st.error("Accept the Terms and Privacy Policy and confirm you are 18 or older.")
            return
        st.session_state.terms_accepted_at = _now()
        st.session_state.terms_version = TERMS_VERSION
        st.session_state.needs_terms = False
        st.rerun()


def _load_profile(ctx: Ctx, user_id: str):
    try:
        return get_my_profile(
            ctx.supabase,
            user_id,
            _now(),
            st.session_state.get("terms_accepted_at"),
            st.session_state.get("terms_version"),
            local_sandbox=ctx.local_sandbox,
        )
    except TermsRequired:
        _terms_form(ctx)
        return None


def _apply_demo(ctx: Ctx):
    if st.session_state.get("_demo_applied") or not ctx.local_sandbox:
        return
    params = st.query_params
    view = query_param(params, "view")
    if view in _VIEW_TO_NAV:
        st.session_state.nav = _VIEW_TO_NAV[view]
    company = query_param(params, "company")
    if company:
        st.session_state.lookup_query = company
        st.session_state.active_lookup = company
        st.session_state.nav = SCORES_PAGE
    if query_param(params, "demo_unconfirmed") == "1":
        st.session_state.user_logged_in = True
        st.session_state.user_email = "unconfirmed@example.com"
        st.session_state.user_id = DEMO_USER_ID
        st.session_state.email_confirmed = False
    elif query_param(params, "demo_login") != "0":
        st.session_state.user_logged_in = True
        st.session_state.user_email = DEMO_EMAIL
        st.session_state.user_id = DEMO_USER_ID
        st.session_state.email_confirmed = True
    st.session_state._demo_applied = True


def _footer():
    st.markdown(
        f"<p class='quiet-footer'>{SHORT_DISCLAIMER} "
        f"<a href='?page=Terms' target='_self'>Terms</a> · "
        f"<a href='?page=Privacy' target='_self'>Privacy</a></p>",
        unsafe_allow_html=True,
    )


def _lookup_disclaimer():
    st.markdown(f"<p class='disclaimer'>{LOOKUP_DISCLAIMER}</p>", unsafe_allow_html=True)


def _sidebar(ctx: Ctx):
    st.sidebar.markdown(f"**{HEADLINE}**")
    st.sidebar.caption(
        "Private job log and anonymous figures" if POOLING_ENABLED else "Private job log. Scores use only your own jobs."
    )
    st.sidebar.radio("Menu", NAV_ITEMS, key="nav")
    if st.session_state.get("user_logged_in"):
        st.sidebar.caption(st.session_state.get("user_email") or "Signed in")
        if st.sidebar.button("Log out"):
            _sign_out(ctx)
            st.rerun()
        if st.sidebar.button("Delete my saved data"):
            _delete_saved(ctx)
            st.rerun()
    else:
        with st.sidebar.expander("Log in"):
            render_auth(ctx, "side")


def _delete_saved(ctx: Ctx):
    user_id = st.session_state.get("user_id")
    if not user_id:
        return
    try:
        delete_my_data(ctx.supabase, user_id)
    except Exception as exc:
        st.error(f"Could not delete saved rows: {exc}")
        return
    _sign_out(ctx)
    st.session_state["_delete_note"] = (
        f"Your jobs and pooling choice were removed. To delete the login itself, email {CONTACT_EMAIL}. "
        "Account data is removed within 30 days."
    )


def _plan_placeholder():
    offer = plan_offer(ctx_price())
    st.button(PLAN_BUTTON, disabled=not offer["checkout_available"], key="plan_button")
    st.caption(PLAN_CAPTION)


def ctx_price() -> str | None:
    return st.session_state.get("_price_id")


def _landing():
    bullets = "".join(f"<li>{item}</li>" for item in BULLETS)
    st.markdown(
        f"<div class='hero'><h1>{HEADLINE}</h1><p class='tagline'>{TAGLINE}</p>"
        f"<p class='alt-tag'>{ALT_TAGLINE}</p><ul>{bullets}</ul></div>",
        unsafe_allow_html=True,
    )
    st.markdown(f"<p class='quiet-line'>{QUIET_LINE}</p>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    if col1.button(SCORES_PAGE, type="primary"):
        _go(SCORES_PAGE)
        st.rerun()
    if col2.button("Open my job log"):
        _go("My jobs")
        st.rerun()
    st.markdown(f"<p class='quiet-line'>{LANDING_STRIP}</p>", unsafe_allow_html=True)
    _plan_placeholder()


def _job_label(job: dict) -> str:
    paid = job.get("paid_on") or "unpaid"
    return f"{job.get('company_name')} · {job.get('job_date')} · {format_money(int(job.get('fee_cents') or 0))} · {paid}"


def _days_label(job: dict) -> str:
    if not job.get("paid_on") or not job.get("job_date"):
        return "—"
    start = date.fromisoformat(str(job["job_date"])[:10])
    end = date.fromisoformat(str(job["paid_on"])[:10])
    return str((end - start).days)


def _my_jobs(ctx: Ctx):
    st.markdown("## My jobs")
    st.caption("This log is visible only on your account. It is not shared.")
    if not st.session_state.get("user_logged_in"):
        st.info("Log in with email to keep a job log.")
        render_auth(ctx, "jobs")
        return
    if not st.session_state.get("email_confirmed"):
        st.warning(VERIFY_GATE)
        return
    user_id = st.session_state.user_id
    try:
        profile = _load_profile(ctx, user_id)
        if profile is None:
            return
        jobs = list_my_jobs(ctx.supabase, user_id)
    except Exception as exc:
        st.error(f"Could not load your jobs: {exc}")
        return
    stats = personal_stats(jobs)
    c1, c2, c3 = st.columns(3)
    c1.metric("Outstanding in your log", format_money(stats["outstanding_cents"]))
    c2.metric("Jobs logged", str(stats["job_count"]))
    c3.metric("Unpaid jobs", str(stats["unpaid_count"]))
    if stats["companies"]:
        st.markdown("**Your average days to payment**")
        st.caption("These averages use only your paid jobs. They are not the pooled company figures.")
        st.dataframe(
            [
                {
                    "Company": row["company_name"],
                    "Your jobs": row["jobs"],
                    "Paid": row["paid"],
                    "Outstanding": format_money(row["outstanding_cents"]),
                    "Your average days": "—" if row["avg_days"] is None else str(row["avg_days"]),
                }
                for row in stats["companies"]
            ],
            hide_index=True,
            width="stretch",
        )
    if jobs:
        st.dataframe(
            [
                {
                    "Company": job.get("company_name"),
                    "Job date": job.get("job_date"),
                    "Fee": format_money(int(job.get("fee_cents") or 0)),
                    "Paid": job.get("paid_on") or "Unpaid",
                    "Days": _days_label(job),
                }
                for job in jobs
            ],
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No jobs yet. Add the first one below.")
    _add_job(ctx, user_id, jobs)
    _edit_job(ctx, user_id, jobs)


def _names_for(ctx: Ctx, query: str) -> list[str]:
    try:
        return company_suggestions(
            ctx.supabase,
            query,
            st.session_state.get("user_id"),
            local_sandbox=ctx.local_sandbox,
            as_of=_today(),
        )
    except Exception:
        return []


def _add_job(ctx: Ctx, user_id: str, jobs: list[dict]):
    st.markdown("### Add a job")
    st.caption(
        "Capital letters and punctuation are ignored. LLC and Inc. stay part of the name. There is no comment field."
    )
    if st.session_state.pop("_reset_new_attested", False):
        st.session_state.new_attested = False
    company = st.text_input("Company", key="new_company", max_chars=60)
    suggestions = _names_for(ctx, company or "")
    picked = "(none)"
    if suggestions:
        picked = st.selectbox("Or pick an existing name", ["(none)", *suggestions], key="new_pick")
    job_date = st.date_input("Job date", value=_today(), key="new_job_date")
    fee = st.number_input("Fee ($)", min_value=0.0, max_value=50000.0, step=5.0, key="new_fee")
    paid = st.checkbox("This job has been paid", key="new_paid")
    paid_on = st.date_input("Date paid", value=_today(), key="new_paid_on")
    attested = st.checkbox(ATTESTATION, key="new_attested")
    chosen_preview = company if picked == "(none)" else picked
    similar_fee = bool(chosen_preview) and different_fee_same_day(
        jobs,
        user_id=user_id,
        company_key=normalize_company_key(chosen_preview),
        job_date=job_date,
        fee_cents=dollars_to_cents(fee),
    )
    if similar_fee:
        st.warning(
            "You already logged this company on this date with a different fee. "
            "Check the box to keep both."
        )
        st.checkbox("Keep both jobs even though the fee differs", key="keep_different_fee")
    if st.button("Add job", type="primary"):
        chosen = company if picked == "(none)" else picked
        paid_date = paid_on if paid else None
        errors = validate_job(
            company_name=chosen,
            job_date=job_date,
            fee_cents=dollars_to_cents(fee),
            paid_on=paid_date,
            attested=attested,
            as_of=_today(),
        )
        if errors:
            for error in errors:
                st.error(error)
            return
        key = normalize_company_key(chosen)
        if duplicate_job(
            jobs,
            user_id=user_id,
            company_key=key,
            job_date=job_date,
            fee_cents=dollars_to_cents(fee),
        ):
            st.error(DUPLICATE_JOB_MESSAGE)
            return
        if different_fee_same_day(
            jobs,
            user_id=user_id,
            company_key=key,
            job_date=job_date,
            fee_cents=dollars_to_cents(fee),
        ) and not st.session_state.get("keep_different_fee"):
            st.warning("Check the box to keep both jobs, or change the fee or the date.")
            return
        try:
            save_job(
                ctx.supabase,
                job_row(
                    user_id=user_id,
                    company_name=chosen,
                    job_date=job_date,
                    fee_cents=dollars_to_cents(fee),
                    paid_on=paid_date,
                    attested=True,
                    now_iso=_now(),
                ),
            )
        except ValueError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Could not save the job: {exc}")
            return
        st.session_state._reset_new_attested = True
        st.success("Job saved in your log.")
        st.rerun()


def _edit_job(ctx: Ctx, user_id: str, jobs: list[dict]):
    if not jobs:
        return
    st.markdown("### Edit or delete")
    labels = [_job_label(job) for job in jobs]
    by_label = dict(zip(labels, jobs))
    choice = st.selectbox("Job", labels, key="edit_choice")
    job = by_label[choice]
    if st.session_state.get("edit_loaded") != job.get("id"):
        st.session_state.edit_company = job.get("company_name") or ""
        st.session_state.edit_job_date = date.fromisoformat(str(job["job_date"])[:10])
        st.session_state.edit_fee = int(job.get("fee_cents") or 0) / 100
        st.session_state.edit_paid = bool(job.get("paid_on"))
        st.session_state.edit_paid_on = date.fromisoformat(str(job["paid_on"])[:10]) if job.get("paid_on") else _today()
        st.session_state.edit_attested = False
        st.session_state.edit_loaded = job.get("id")
    company = st.text_input("Company", key="edit_company", max_chars=60)
    job_date = st.date_input("Job date", key="edit_job_date")
    fee = st.number_input("Fee ($)", min_value=0.0, max_value=50000.0, step=5.0, key="edit_fee")
    paid = st.checkbox("This job has been paid", key="edit_paid")
    paid_on = st.date_input("Date paid", key="edit_paid_on")
    attested = st.checkbox(ATTESTATION, key="edit_attested")
    col1, col2 = st.columns(2)
    if col1.button("Save changes"):
        paid_date = paid_on if paid else None
        errors = validate_job(
            company_name=company,
            job_date=job_date,
            fee_cents=dollars_to_cents(fee),
            paid_on=paid_date,
            attested=attested,
            as_of=_today(),
        )
        if errors:
            for error in errors:
                st.error(error)
        elif duplicate_job(
            jobs,
            user_id=user_id,
            company_key=normalize_company_key(company),
            job_date=job_date,
            fee_cents=dollars_to_cents(fee),
            ignore_id=job.get("id"),
        ):
            st.error(DUPLICATE_JOB_MESSAGE)
        else:
            try:
                save_job(
                    ctx.supabase,
                    job_row(
                        user_id=user_id,
                        company_name=company,
                        job_date=job_date,
                        fee_cents=dollars_to_cents(fee),
                        paid_on=paid_date,
                        attested=True,
                        now_iso=_now(),
                        job_id=job.get("id"),
                    ),
                )
            except ValueError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Could not update the job: {exc}")
            else:
                st.session_state.edit_loaded = None
                st.success("Job updated.")
                st.rerun()
    if col2.button("Delete job"):
        try:
            delete_job(ctx.supabase, user_id, job.get("id"))
        except Exception as exc:
            st.error(f"Could not delete the job: {exc}")
        else:
            st.session_state.edit_loaded = None
            st.success("Job deleted from your log.")
            st.rerun()


def _my_company_scores(ctx: Ctx):
    st.markdown("## My company scores")
    st.caption(PERSONAL_SCORE_LABEL)
    if not st.session_state.get("user_logged_in"):
        st.info("Log in to see scores from your own jobs.")
        render_auth(ctx, "lookup")
        _lookup_disclaimer()
        return
    if not st.session_state.get("email_confirmed"):
        st.warning(VERIFY_GATE)
        _lookup_disclaimer()
        return
    user_id = st.session_state.user_id
    try:
        jobs = list_my_jobs(ctx.supabase, user_id)
    except Exception as exc:
        st.error(f"Could not load your jobs: {exc}")
        _lookup_disclaimer()
        return
    stats = personal_stats(jobs)
    names = [row["company_name"] for row in stats["companies"]]
    picked = st.session_state.pop("_lookup_pick", None)
    if picked:
        st.session_state.lookup_query = picked
        st.session_state.active_lookup = picked
    if "lookup_query" not in st.session_state:
        st.session_state.lookup_query = ""
    if names:
        choice = st.selectbox("Companies in your log", names, key="own_company")
        if st.button("Show this company", type="primary"):
            st.session_state.active_lookup = choice
            st.session_state.lookup_query = choice
            st.rerun()
    query = st.text_input("Or type a company from your log", key="lookup_query")
    if st.button("Show my score"):
        st.session_state.active_lookup = query
        st.rerun()
    active = (st.session_state.get("active_lookup") or "").strip()
    if not active:
        st.caption("Pick a company you have logged. A name you have not logged has no score.")
        _lookup_disclaimer()
        return
    key = normalize_company_key(active)
    if len(key) < 2:
        st.error("Enter a company name.")
        _lookup_disclaimer()
        return
    try:
        score = my_company_score(ctx.supabase, user_id, key, _today())
    except Exception as exc:
        st.error(f"Could not load your score: {exc}")
        _lookup_disclaimer()
        return
    _render_personal_score(active, score)
    _lookup_disclaimer()


def _render_personal_score(typed: str, score: dict):
    st.subheader(score.get("display_name") or typed.strip())
    st.caption(PERSONAL_SCORE_LABEL)
    if not score.get("job_count"):
        st.info("You have no logged jobs for this company.")
        return
    c1, c2, c3 = st.columns(3)
    average = score.get("avg_days_to_pay")
    c1.metric(AVERAGE_LABEL, "—" if average is None else str(average))
    c2.metric("Jobs in this score", str(score.get("job_count")))
    c3.metric("Paid within 30 days", f"{score.get('paid_within_30_pct')}%")
    c4, c5, c6 = st.columns(3)
    c4.metric("Paid within 60 days", f"{score.get('paid_within_60_pct')}%")
    c5.metric("Paid within 90 days", f"{score.get('paid_within_90_pct')}%")
    c6.metric("Still unpaid after 90 days", f"{score.get('unpaid_past_90_pct')}%")
    st.caption(
        "These numbers use only the jobs you logged for this company. "
        "A recent unpaid job stays in the count, so it pulls the paid-within percentages down. "
        "It is not part of the average."
    )


def _lookup(ctx: Ctx):
    if not POOLING_ENABLED:
        _my_company_scores(ctx)
        return
    st.markdown("## Look up a company")
    st.caption("Search before you accept an offer. Sign in to see figures. They appear only when the pooled sample is large enough.")
    if not st.session_state.get("user_logged_in"):
        st.info("Log in to look up a company.")
        render_auth(ctx, "lookup")
        _lookup_disclaimer()
        return
    if not st.session_state.get("email_confirmed"):
        st.warning(VERIFY_GATE)
        _lookup_disclaimer()
        return
    picked = st.session_state.pop("_lookup_pick", None)
    if picked:
        st.session_state.lookup_query = picked
        st.session_state.active_lookup = picked
    if "lookup_query" not in st.session_state:
        st.session_state.lookup_query = ""
    query = st.text_input("Company name", key="lookup_query")
    if st.button("Look up", type="primary"):
        st.session_state.active_lookup = query
        st.rerun()
    active = (st.session_state.get("active_lookup") or "").strip()
    if not active:
        _lookup_disclaimer()
        return
    key = normalize_company_key(active)
    if len(key) < 2:
        st.error("Enter a company name.")
        _lookup_disclaimer()
        return
    try:
        score = public_score(ctx.supabase, key, local_sandbox=ctx.local_sandbox, as_of=_today())
    except Exception as exc:
        st.error(f"Lookup failed: {exc}")
        _lookup_disclaimer()
        return
    _render_score(active, score)
    suggestions = _names_for(ctx, query or active)
    if suggestions:
        st.caption("Existing names")
        for label in suggestions:
            if st.button(f"Look up {label}", key=f"use_{normalize_company_key(label)}"):
                st.session_state._lookup_pick = label
                st.rerun()
    _lookup_disclaimer()


def _render_score(typed: str, score: dict):
    if not score.get("enough_data"):
        st.subheader(typed.strip())
        st.markdown(f"**{NOT_ENOUGH}**")
        st.caption(NOT_ENOUGH_DETAIL)
        return
    st.subheader(score.get("display_name") or typed.strip())
    c1, c2, c3 = st.columns(3)
    average = score.get("avg_days_to_pay")
    c1.metric(AVERAGE_LABEL, "—" if average is None else str(average))
    c2.metric("Paid jobs in this average", score.get("paid_sample_bucket") or "—")
    c3.metric("Paid within 30 days", f"{score.get('paid_within_30_pct')}%")
    c4, c5, c6 = st.columns(3)
    c4.metric("Paid within 60 days", f"{score.get('paid_within_60_pct')}%")
    c5.metric("Paid within 90 days", f"{score.get('paid_within_90_pct')}%")
    c6.metric("Still unpaid after 90 days", f"{score.get('unpaid_past_90_pct')}%")
    st.caption(
        f"Logged jobs in this figure: {score.get('sample_bucket') or '—'}. "
        "Days and shares are rounded. Counts are ranges, not exact numbers. "
        "A recent unpaid job stays in the pool, so it pulls the paid-within percentages down. It is not part of the average."
    )


def _pooling(ctx: Ctx):
    st.markdown("## Pooling")
    st.markdown(POOL_EXPLANATION)
    if not st.session_state.get("user_logged_in"):
        st.info("Log in to turn pooling on or off. It stays off until you turn it on.")
        render_auth(ctx, "pool")
        return
    if not st.session_state.get("email_confirmed"):
        st.warning(VERIFY_GATE)
        return
    user_id = st.session_state.user_id
    try:
        profile = _load_profile(ctx, user_id)
        if profile is None:
            return
    except Exception as exc:
        st.error(f"Could not load your setting: {exc}")
        return
    if st.session_state.get("pool_loaded_for") != user_id:
        st.session_state.pool_opt_in = bool(profile.get("pool_opt_in"))
        st.session_state.pool_loaded_for = user_id
    if profile.get("pool_opt_in"):
        st.markdown("**Pooling is on.** Your jobs are included in company figures.")
    else:
        st.markdown("**Pooling is off.** Your jobs stay in your private log and are not included in company figures.")
    opted = st.checkbox("Include my jobs in anonymous company figures", key="pool_opt_in")
    if st.button("Save pooling choice", type="primary"):
        try:
            set_pool_opt_in(ctx.supabase, user_id, opted, _now())
        except Exception as exc:
            st.error(f"Could not save the setting: {exc}")
        else:
            if opted:
                st.success("Pooling is on. Your jobs are included in company figures.")
            else:
                st.success("Pooling is off. Your jobs have left the company figures. Your log is unchanged.")
            st.rerun()


def _response(ctx: Ctx):
    st.markdown("## Company response")
    st.markdown(
        "A company can ask us to look at a figure. Send the company name, a contact email, and a short message. "
        "We may review it. **It is not posted on the lookup, and it does not change the figures.**"
    )
    company = st.text_input("Company name", key="response_company", max_chars=60)
    email = st.text_input("Contact email", key="response_email")
    message = st.text_area("Message", key="response_message", max_chars=2000, height=140)
    if st.button("Submit for review", type="primary"):
        if not _record_attempt(ctx, "response", email):
            return
        try:
            submit_paidspan_response(
                ctx.supabase,
                company_name=company,
                contact_email=email,
                message=message,
                submitted_by=st.session_state.get("user_id"),
                now_iso=_now(),
                local_sandbox=ctx.local_sandbox,
            )
        except ValueError as exc:
            st.error(str(exc))
        except Exception as exc:
            if "too many requests" in str(exc).lower():
                st.error("That email already sent several requests today. Try again tomorrow.")
            else:
                st.error(f"Could not save the request: {exc}")
        else:
            st.success(RESPONSE_SAVED)
    st.markdown("### What happens next")
    st.markdown(
        "1. The request is stored with status pending review.\n"
        "2. We may review it. This page does not publish replies.\n"
        "3. We may email the contact address. The app does not send that email by itself.\n"
        "4. If a logged job is wrong, the notary who entered it corrects or deletes it, or turns pooling off. "
        "That is what changes the figures.\n"
        "5. We may mark the request reviewed or closed. Closing it does not post it."
    )


def _method():
    st.markdown("## How scores work")
    st.caption(QUIET_LINE)
    for paragraph in METHOD_PARAGRAPHS:
        st.markdown(paragraph)
    if POOLING_ENABLED:
        st.markdown("Company responses may be reviewed and are not published. See Company response.")
    else:
        st.markdown("This version does not show a company figure to anyone else, so there is no company response form.")
    _lookup_disclaimer()


def run(ctx: Ctx):
    st.markdown(THEME_CSS, unsafe_allow_html=True)
    _init()
    st.session_state["_price_id"] = ctx.price_id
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
    if st.session_state.get("_delete_note"):
        st.success(st.session_state.pop("_delete_note"))
    if ctx.local_sandbox:
        st.caption("Local demo. Sample jobs are fictional. Nothing here is saved to a server.")
    _sidebar(ctx)
    page = st.session_state.get("nav") or "Home"
    if page not in NAV_ITEMS:
        page = "Home"
        st.session_state.nav = "Home"
    if page == "Home":
        _landing()
    elif page == "My jobs":
        _my_jobs(ctx)
    elif page == SCORES_PAGE:
        _lookup(ctx)
    elif page == "Pooling" and POOLING_ENABLED:
        _pooling(ctx)
    elif page == "Company response" and POOLING_ENABLED:
        _response(ctx)
    elif page == "How scores work":
        _method()
    elif page == "Terms":
        st.markdown(terms_markdown())
    elif page == "Privacy":
        st.markdown(privacy_markdown())
    _footer()
