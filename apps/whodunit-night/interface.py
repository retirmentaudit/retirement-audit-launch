"""Streamlit screens for Whodunit Night."""

from __future__ import annotations

import html
import random
from dataclasses import dataclass
from datetime import datetime, timezone

import streamlit as st

from cast_bank import THEME_LIST
from checkout import (
    PRICE_SETUP_ERROR,
    PRODUCT,
    UNLOCK_TOKEN_SETUP_ERROR,
    checkout_block_reason,
    commit_unlock,
    fulfillment_decision,
    onetime_checkout_params,
    PRICE_LABEL,
)
from copy_text import (
    AI_LABEL,
    ALT_TAGLINE,
    BULLETS,
    CHECKOUT_BUTTON,
    CONTENT_WARNING,
    FICTION_DISCLAIMER,
    GUEST_CHECKBOX,
    HEADLINE,
    HOST_CHECKBOX,
    QUIET_LINE,
    REFUND_TERMS,
    SHORT_DISCLAIMER,
    TAGLINE,
    TAMER_NOTE,
    TERMS_CHECKBOX,
    UNLOCK_BUTTON,
    WARNING_CHECKBOX,
    privacy_markdown,
    terms_markdown,
)
from demo import DEMO_EMAIL, DEMO_USER_ID, demo_checkout_session, demo_retrieved_session, query_param
from engine import validate_party
from generate import generate_kit
from model import AGE_RANGES, GuestInput, PartyInput
from moderate import kit_plain_text, moderate_kit
from parties import sample_party
from pdf_kit import build_pdf
from prose import refresh_delivery, replace_sheet_field
from serialize import kit_from_dict, kit_to_dict, party_to_dict
from store import is_expired, kit_row, sort_newest_first, unlock_is_active
from theme import THEME_CSS

NAV = ("Home", "Plan the party", "Preview", "My kits", "How it's solved", "Disclaimer", "Terms", "Privacy")
THEME_TITLES = tuple(theme.title for theme in THEME_LIST)
TITLE_TO_ID = {theme.title: theme.id for theme in THEME_LIST}
ID_TO_TITLE = {theme.id: theme.title for theme in THEME_LIST}
TONE_PG13 = "PG-13 (default)"
TONE_CHEEKY = "Cheeky party humor (adults)"
EDIT_FIELDS = ("hook", "costume", "want", "secret", "knows", "delivery", "trait_line")


@dataclass
class Ctx:
    supabase: object
    stripe: object
    price_id: str | None
    app_url: str
    local_sandbox: bool
    unlock_token: str | None = None
    openai_client: object | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _go(page: str):
    st.session_state["_nav_to"] = page


def _consume_nav():
    target = st.session_state.pop("_nav_to", None)
    if target:
        st.session_state.nav = target


def _init():
    defaults = {
        "nav": "Home",
        "user_logged_in": False,
        "user_email": None,
        "user_id": None,
        "unlock_row": None,
        "party_size": 6,
        "theme_title": THEME_TITLES[0],
        "tone_choice": TONE_PG13,
        "vibe": "",
        "victim_choice": "A fictional host who is not a guest",
        "host_18": False,
        "guests_18": False,
        "warning_ack": False,
        "agreed_terms": False,
        "seed": 1,
        "_salt": 1,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    for index in range(12):
        st.session_state.setdefault(f"g_name_{index}", "")
        st.session_state.setdefault(f"g_age_{index}", AGE_RANGES[1])
        st.session_state.setdefault(f"g_trait_{index}", "")


def _fill_sample(tone: str):
    party, seed = sample_party(tone)
    st.session_state.theme_title = ID_TO_TITLE[party.theme_id]
    st.session_state.tone_choice = TONE_CHEEKY if party.tone == "adult" else TONE_PG13
    st.session_state.vibe = party.vibe
    st.session_state.party_size = len(party.guests)
    st.session_state.victim_choice = "A fictional host who is not a guest"
    st.session_state.host_18 = True
    st.session_state.guests_18 = True
    st.session_state.warning_ack = party.warning_acked
    st.session_state.seed = seed
    for index in range(12):
        if index < len(party.guests):
            guest = party.guests[index]
            st.session_state[f"g_name_{index}"] = guest.name
            st.session_state[f"g_age_{index}"] = guest.age_range
            st.session_state[f"g_trait_{index}"] = guest.trait
        else:
            st.session_state[f"g_name_{index}"] = ""
            st.session_state[f"g_age_{index}"] = AGE_RANGES[1]
            st.session_state[f"g_trait_{index}"] = ""


def _tone() -> str:
    return "adult" if st.session_state.tone_choice == TONE_CHEEKY else "tamer"


def _party_from_state() -> PartyInput:
    count = int(st.session_state.party_size)
    guests = []
    for index in range(count):
        guests.append(
            GuestInput(
                slot=index + 1,
                name=str(st.session_state.get(f"g_name_{index}") or "").strip(),
                age_range=str(st.session_state.get(f"g_age_{index}") or ""),
                trait=str(st.session_state.get(f"g_trait_{index}") or "").strip(),
            )
        )
    victim_guest = st.session_state.victim_choice == "One guest's character is found at the start"
    return PartyInput(
        theme_id=TITLE_TO_ID.get(st.session_state.theme_title, "harbor"),
        vibe=str(st.session_state.vibe or "").strip(),
        tone=_tone(),
        guests=tuple(guests),
        victim_mode="guest" if victim_guest else "npc",
        victim_slot=1 if victim_guest else None,
        host_attested=bool(st.session_state.host_18),
        guests_attested=bool(st.session_state.guests_18),
        warning_acked=bool(st.session_state.warning_ack),
    )


def _store_kit(kit):
    st.session_state.kit = kit_to_dict(kit)
    st.session_state.seed = kit.seed
    for sheet in kit.sheets:
        for field in EDIT_FIELDS:
            st.session_state[f"edit_{sheet.character_id}_{field}"] = getattr(sheet, field)


def _current_kit():
    raw = st.session_state.get("kit")
    if not raw:
        return None
    return kit_from_dict(raw)


def _safety_id() -> str:
    from openai_guard import safety_identifier

    stable = st.session_state.get("user_id") or st.session_state.setdefault("_anon_id", "session")
    return safety_identifier(str(stable))


def _moderator():
    from openai_guard import classify_text

    if st.session_state.get("_local_sandbox"):
        return lambda _text, _safety: []
    client = st.session_state.get("_openai_client")

    def _call(text, safety):
        return classify_text(client, text, safety)

    return _call


def _make_kit(party, seed):
    if not st.session_state.get("_local_sandbox") and st.session_state.get("_openai_client") is None:
        raise RuntimeError("OpenAI Moderation is not configured, so this kit stays hidden.")
    return generate_kit(
        party,
        seed,
        client=None if st.session_state.get("_local_sandbox") else st.session_state.get("_openai_client"),
        moderator=_moderator(),
        safety_id=_safety_id(),
    )


# ---------- auth and unlock, same shape as the other apps ----------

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


def _save_unlock(ctx: Ctx, update: dict) -> str:
    if not ctx.unlock_token:
        st.error(UNLOCK_TOKEN_SETUP_ERROR)
        return "rejected"
    decision = commit_unlock(
        session=st.session_state.get("_return_session"),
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
            "record_whodunit_unlock",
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


def _checkout_party() -> PartyInput:
    kit = _current_kit()
    if kit is not None:
        return kit.party
    return _party_from_state()


def _checkout_url(ctx: Ctx) -> str | None:
    party = _checkout_party()
    reason = checkout_block_reason(
        agreed_to_terms=bool(st.session_state.get("agreed_terms")),
        price_id=ctx.price_id,
        logged_in=bool(st.session_state.get("user_logged_in")),
        host_attested=party.host_attested,
        guests_attested=party.guests_attested,
        warning_acked=party.warning_acked,
        tone=party.tone,
    )
    if reason:
        return None
    if st.session_state.get("_checkout_url") and st.session_state.get("_checkout_user_id") == st.session_state.user_id:
        return st.session_state._checkout_url
    params = onetime_checkout_params(st.session_state.user_id, st.session_state.user_email, ctx.price_id, ctx.app_url)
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
        st.info("Checkout was canceled. The free preview is still here.")
        return
    if status != "success":
        return
    session_id = query_param(st.query_params, "session_id")
    st.session_state._checkout_url = None
    if not st.session_state.get("user_logged_in"):
        st.warning("Log in on this page so the payment can be matched to your account.")
        render_auth(ctx, "return")
        return
    if not session_id or st.session_state.get("_handled_session") == session_id:
        return
    st.session_state._handled_session = session_id
    try:
        if ctx.local_sandbox:
            session = demo_retrieved_session(session_id, st.session_state.user_id, st.session_state.user_email, ctx.price_id)
        else:
            session = ctx.stripe.checkout.Session.retrieve(session_id, expand=["line_items"])
    except Exception as exc:
        st.error(f"Checkout could not be confirmed: {exc}")
        return
    st.session_state._return_session = session
    decision = fulfillment_decision(
        session,
        st.session_state.user_id,
        st.session_state.user_email,
        st.session_state.get("unlock_row"),
        _now(),
        ctx.price_id,
    )
    if decision["reason"] == "unlocked" and decision["update"]:
        outcome = _save_unlock(ctx, decision["update"])
        if outcome == "recorded":
            st.success("The full kit is unlocked on this account.")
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
    view = query_param(params, "view") or query_param(params, "page")
    tone = "adult" if query_param(params, "demo_tone") in ("adult", "cheeky") else "tamer"
    if query_param(params, "demo_missing_price") == "1":
        ctx.price_id = None
    nav_for_view = {
        "home": "Home",
        "plan": "Plan the party",
        "preview": "Preview",
        "terms": "Terms",
        "privacy": "Privacy",
        "disclaimer": "Disclaimer",
        "solved": "How it's solved",
        "kits": "My kits",
    }
    if query_param(params, "demo_sample") == "1" or view == "plan":
        _fill_sample(tone)
    if view in nav_for_view:
        st.session_state.nav = nav_for_view[view]
    if query_param(params, "demo_sample") == "1" and view not in ("plan", "terms", "privacy", "disclaimer", "home", "solved"):
        party, seed = sample_party(tone)
        st.session_state.seed = seed
        _store_kit(_make_kit(party, seed))
        st.session_state.nav = "Preview"
    if query_param(params, "demo_login") == "1" or query_param(params, "demo_user") == "paid":
        st.session_state.user_logged_in = True
        st.session_state.user_email = DEMO_EMAIL
        st.session_state.user_id = DEMO_USER_ID
    if query_param(params, "demo_terms") == "1":
        st.session_state.agreed_terms = True
    if query_param(params, "demo_user") == "paid":
        st.session_state.unlock_row = {
            "user_id": DEMO_USER_ID,
            "product": PRODUCT,
            "stripe_checkout_session_id": "cs_demo_paid",
            "paid_at": "2026-12-01T00:00:00+00:00",
        }
    st.session_state._demo_applied = True


def _purge_expired(ctx: Ctx):
    user_id = st.session_state.get("user_id")
    if not user_id or st.session_state.get("_purged"):
        return
    st.session_state._purged = True
    try:
        result = ctx.supabase.table("whodunit_kits").select("*").eq("user_id", user_id).execute()
    except Exception:
        return
    for row in result.data or []:
        if is_expired(row):
            try:
                ctx.supabase.table("whodunit_kits").delete().eq("id", row.get("id")).execute()
            except Exception:
                pass


def _delete_kits(ctx: Ctx):
    user_id = st.session_state.get("user_id")
    if not user_id:
        return
    try:
        ctx.supabase.table("whodunit_kits").delete().eq("user_id", user_id).execute()
    except Exception as exc:
        st.error(f"Could not delete saved kits: {exc}")
        return
    st.session_state["_delete_note"] = (
        "Saved kits and guest names were deleted. Your unlock stays, so you can build a new kit. "
        "To delete the login itself, email retirementaudit@gmail.com."
    )


def _sidebar(ctx: Ctx):
    st.sidebar.markdown("**Whodunit Night**")
    st.sidebar.caption(f"18+ · one-time ${PRICE_LABEL}")
    st.sidebar.radio("Menu", NAV, key="nav")
    if st.session_state.get("user_logged_in"):
        st.sidebar.caption(st.session_state.get("user_email") or "Signed in")
        if unlock_is_active(st.session_state.get("unlock_row")):
            st.sidebar.caption("Full kit unlocked")
        if st.sidebar.button("Log out"):
            _sign_out(ctx)
            st.rerun()
        if st.sidebar.button("Delete my kit/data"):
            _delete_kits(ctx)
            st.rerun()
    else:
        with st.sidebar.expander("Log in to save a kit"):
            render_auth(ctx, "side")


def _footer():
    st.markdown(
        f"<p class='quiet-footer'>{html.escape(SHORT_DISCLAIMER)} "
        f"<a href='?view=terms' target='_self'>Terms</a> · "
        f"<a href='?view=privacy' target='_self'>Privacy</a></p>",
        unsafe_allow_html=True,
    )


def _home():
    bullets = "".join(f"<li>{html.escape(item)}</li>" for item in BULLETS)
    st.markdown(
        f"<div class='hero'><div class='banner'>18+ only</div><h1>{HEADLINE}</h1>"
        f"<p class='tagline'>{html.escape(TAGLINE)}</p><p class='alt-tag'>{html.escape(ALT_TAGLINE)}</p>"
        f"<ul>{bullets}</ul></div>",
        unsafe_allow_html=True,
    )
    st.markdown(f"<p class='quiet-line'>{html.escape(QUIET_LINE)}</p>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    if col1.button("Plan a party", type="primary"):
        _go("Plan the party")
        st.rerun()
    if col2.button("Preview a sample party"):
        _fill_sample("tamer")
        party, seed = sample_party("tamer")
        _store_kit(_make_kit(party, seed))
        _go("Preview")
        st.rerun()


def _plan():
    st.markdown("## Plan the party")
    st.caption("First names or nicknames only. Age ranges start at 18, not exact ages. No photos, last names, phones, or schools.")
    st.selectbox("Setting", THEME_TITLES, key="theme_title")
    st.radio("Tone", (TONE_PG13, TONE_CHEEKY), key="tone_choice")
    if _tone() == "adult":
        st.warning(CONTENT_WARNING)
        st.checkbox(WARNING_CHECKBOX, key="warning_ack")
    else:
        st.info(TAMER_NOTE)
    st.text_input("Optional vibe, in your own words", key="vibe", max_chars=200)
    st.number_input("Party size", min_value=4, max_value=12, step=1, key="party_size")
    st.selectbox(
        "Who is found at the start?",
        ("A fictional host who is not a guest", "One guest's character is found at the start"),
        key="victim_choice",
    )
    if st.session_state.victim_choice.startswith("One guest"):
        st.caption("Guest 1's character is the one who is found. They get a booklet and sit out the investigation. Everyone else is a suspect.")
    st.markdown("**Guests**")
    for index in range(int(st.session_state.party_size)):
        cols = st.columns([2, 2, 3])
        cols[0].text_input("First name or nickname", key=f"g_name_{index}", max_chars=24)
        cols[1].selectbox("Age range", AGE_RANGES, key=f"g_age_{index}")
        cols[2].text_input("Optional joke (fiction only)", key=f"g_trait_{index}", max_chars=140)
    st.checkbox(HOST_CHECKBOX, key="host_18")
    st.checkbox(GUEST_CHECKBOX, key="guests_18")
    if st.button("Build the free preview", type="primary"):
        party = _party_from_state()
        errors = validate_party(party)
        if errors:
            for error in errors:
                st.error(error)
            return
        seed = random.randint(1, 1_000_000)
        try:
            kit = _make_kit(party, seed)
        except Exception as exc:
            st.error(f"That party did not produce a fair mystery. Adjust a name and try again. {exc}")
            return
        _store_kit(kit)
        _go("Preview")
        st.rerun()


def _cast_html(kit) -> str:
    cards = []
    for sheet in kit.sheets:
        if not sheet.played_by:
            continue
        cards.append(
            "<div class='cast'>"
            f"<p class='who'>Played by {html.escape(sheet.played_by)}</p>"
            f"<p class='role'>{html.escape(sheet.role_name)}</p>"
            f"<p>{html.escape(sheet.hook)}</p></div>"
        )
    return "<div class='cast-grid'>" + "".join(cards) + "</div>"


def _preview(ctx: Ctx):
    kit = _current_kit()
    if kit is None:
        st.info("Build a party first. The preview is the cast and the opening scene.")
        if st.button("Plan the party"):
            _go("Plan the party")
            st.rerun()
        return
    label = "Cheeky party humor" if kit.skeleton.tone == "adult" else "PG-13"
    st.markdown(f"<div class='banner'>{label} · 18+</div>", unsafe_allow_html=True)
    st.markdown(f"## {html.escape(kit.skeleton.theme_title)}")
    st.markdown(f"<div class='scene'><p>{html.escape(kit.opening)}</p></div>", unsafe_allow_html=True)
    st.markdown("### The cast")
    st.caption("Free preview. Screenshot it if you want. There is no public link, so real names stay on this screen.")
    if st.session_state.get("_local_sandbox"):
        st.caption("Local demo: OpenAI Moderation is not called. A hosted copy hides the kit until Moderation comes back clear.")
    st.markdown(_cast_html(kit), unsafe_allow_html=True)
    st.caption(f"{FICTION_DISCLAIMER} {AI_LABEL}")
    if unlock_is_active(st.session_state.get("unlock_row")):
        _full(ctx, kit)
    else:
        _paywall(ctx)


def _paywall(ctx: Ctx):
    st.markdown(
        "<div class='lock'><b>Full kit — one-time $" + PRICE_LABEL + "</b><ul>"
        "<li>A character booklet for every guest: secret, costume, and what they know</li>"
        "<li>Three rounds of private clue packets</li>"
        "<li>Host guide, timing, and the reveal</li>"
        "<li>A printable PDF, one page per character booklet</li>"
        "<li>Edit any character, or regenerate the kit, for free</li></ul>"
        f"<p>{html.escape(REFUND_TERMS)}</p></div>",
        unsafe_allow_html=True,
    )
    st.checkbox(TERMS_CHECKBOX, key="agreed_terms")
    st.caption("Read the Terms in the menu before checking the box. Checkout stays closed until it's checked.")
    if not ctx.price_id:
        st.error(PRICE_SETUP_ERROR)
        return
    if not ctx.local_sandbox and not ctx.unlock_token:
        st.error(UNLOCK_TOKEN_SETUP_ERROR)
        return
    party = _checkout_party()
    reason = checkout_block_reason(
        agreed_to_terms=bool(st.session_state.get("agreed_terms")),
        price_id=ctx.price_id,
        logged_in=bool(st.session_state.get("user_logged_in")),
        host_attested=party.host_attested,
        guests_attested=party.guests_attested,
        warning_acked=party.warning_acked or party.tone != "adult",
        tone=party.tone,
    )
    if reason == "terms_required":
        st.caption("Check the box to agree to the Terms before checkout.")
        return
    if reason == "login_required":
        st.markdown("**Create an account or log in so the kit stays unlocked. No subscription.**")
        render_auth(ctx, "pay")
        return
    if reason:
        st.info("Checkout is not available for this visit.")
        return
    if ctx.local_sandbox:
        st.caption("Local demo: this button does not contact Stripe.")
    try:
        url = _checkout_url(ctx)
    except Exception as exc:
        st.error(str(exc))
        return
    if url:
        st.link_button(CHECKOUT_BUTTON, url, type="primary")


def _full(ctx: Ctx, kit):
    st.success("Full kit unlocked. Read it before you print it.")
    for title, body in kit.host_sections:
        with st.expander(title, expanded=title == "Before you start"):
            st.write(body)
    st.markdown("### Character booklets")
    for sheet in kit.sheets:
        who = f"Played by {sheet.played_by}" if sheet.played_by else sheet.role_name
        with st.expander(f"{sheet.role_name} — {who}", expanded=sheet.is_culprit):
            st.markdown(f"**{html.escape(sheet.hook)}**")
            for field, label in (
                ("costume", "Costume"),
                ("want", "What you want"),
                ("secret", "Secret"),
                ("knows", "What you know"),
                ("delivery", "How to play it"),
                ("trait_line", "Inside joke, as fiction"),
            ):
                st.text_area(label, key=f"edit_{sheet.character_id}_{field}", height=80)
            cols = st.columns(2)
            cols[0].button("Save this character", key=f"save_{sheet.character_id}", on_click=_save_character, args=(sheet.character_id,))
            cols[1].button("New tone line (free)", key=f"tone_{sheet.character_id}", on_click=_regen_line, args=(sheet.character_id,))
    if st.session_state.get("_edit_error"):
        st.error("That edit was not saved. " + "; ".join(st.session_state._edit_error))
    st.markdown("### Clue packets")
    for packet in kit.packets:
        with st.expander(f"{packet.role_name} — played by {packet.played_by}"):
            for number, notes in packet.rounds:
                st.markdown(f"**Round {number}**")
                for note in notes:
                    st.write(note)
    st.markdown("### Solution")
    st.caption("Host only. Read it after the vote.")
    st.write(kit.reveal_script)
    pdf = build_pdf(kit)
    st.download_button("Download the printable kit", data=pdf, file_name="whodunit-night.pdf", mime="application/pdf")
    cols = st.columns(2)
    cols[0].button("Build a new solvable kit (free)", on_click=_regen_kit)
    if st.session_state.get("user_logged_in"):
        if cols[1].button("Save this kit on my account"):
            _save_kit(ctx, kit)
    if ctx.openai_client is not None:
        st.caption("Optional polish sends the opening and the role names only, with store set to false. Age ranges and your email stay here.")
        if st.button("Polish the opening"):
            from prose import polish_opening

            polished = polish_opening(ctx.openai_client, kit)
            _store_kit(polished)
            st.rerun()


def _save_character(character_id: str):
    kit = _current_kit()
    if kit is None:
        return
    for field in EDIT_FIELDS:
        kit = replace_sheet_field(kit, character_id, field, str(st.session_state.get(f"edit_{character_id}_{field}") or ""))
    from moderation_log import record_block
    from openai_guard import classify_text

    reasons = moderate_kit(kit)
    if not reasons and not st.session_state.get("_local_sandbox"):
        reasons = classify_text(st.session_state.get("_openai_client"), kit_plain_text(kit), _safety_id())
    if reasons:
        record_block(reasons)
        st.session_state._edit_error = reasons
        return
    st.session_state._edit_error = None
    st.session_state.kit = kit_to_dict(kit)


def _regen_line(character_id: str):
    kit = _current_kit()
    if kit is None:
        return
    salt = int(st.session_state.get("_salt") or 1) + 1
    st.session_state._salt = salt
    kit = refresh_delivery(kit, character_id, salt)
    sheet = next(item for item in kit.sheets if item.character_id == character_id)
    st.session_state[f"edit_{character_id}_delivery"] = sheet.delivery
    st.session_state.kit = kit_to_dict(kit)


def _regen_kit():
    kit = _current_kit()
    party = kit.party if kit else _party_from_state()
    seed = int(st.session_state.get("seed") or 1) + 17
    try:
        fresh = _make_kit(party, seed)
    except Exception as exc:
        st.session_state._edit_error = [str(exc)]
        return
    st.session_state._edit_error = None
    _store_kit(fresh)


def _save_kit(ctx: Ctx, kit):
    if not unlock_is_active(st.session_state.get("unlock_row")):
        st.info(f"Saving a kit is part of the ${PRICE_LABEL} unlock.")
        return
    row = kit_row(
        st.session_state.user_id,
        kit.skeleton.theme_title,
        party_to_dict(kit.party),
        kit_to_dict(kit),
        _now(),
    )
    try:
        ctx.supabase.table("whodunit_kits").insert(row).execute()
    except Exception as exc:
        st.error(f"Could not save the kit: {exc}")
        return
    st.success("Saved. It is deleted automatically after 30 days, or sooner if you use Delete my kit/data.")


def _kits(ctx: Ctx):
    st.markdown("## My kits")
    st.caption("Saved kits are deleted after 30 days. There is no public gallery.")
    if not st.session_state.get("user_logged_in"):
        st.info("Log in to see kits saved on your account.")
        render_auth(ctx, "kits")
        return
    try:
        result = ctx.supabase.table("whodunit_kits").select("*").eq("user_id", st.session_state.user_id).execute()
        rows = [row for row in sort_newest_first(list(result.data or [])) if not is_expired(row)]
    except Exception as exc:
        st.error(f"Could not load kits: {exc}")
        return
    if not rows:
        st.write("No saved kits.")
        return
    for row in rows:
        label = f"{row.get('name') or 'Kit'} · expires {str(row.get('expires_at') or '')[:10]}"
        cols = st.columns([4, 1])
        cols[0].write(label)
        if cols[1].button("Open", key=f"open_{row.get('id')}"):
            _store_kit(kit_from_dict(row["kit"]))
            _go("Preview")
            st.rerun()


def _solved():
    st.markdown("## How a kit gets one answer")
    st.write(
        "Before any character is written, the app builds a plot: one victim, one culprit, a motive, a means, "
        "an opportunity, a timeline, and a clue for every other suspect that an outside witness can confirm. "
        "Red herrings point at someone a later clue clears. A checker then refuses the plot unless every "
        "innocent is cleared, the culprit is not cleared, and the three proof clues name that same person. "
        "Only a plot that passes is written up. You can read the steps on the solution page after you unlock a kit."
    )
    st.caption(FICTION_DISCLAIMER)


def _disclaimer():
    st.markdown("## Disclaimer")
    st.markdown(SHORT_DISCLAIMER)
    st.markdown(CONTENT_WARNING)
    st.markdown(TAMER_NOTE)
    st.markdown(
        "AI-assisted output can be wrong. Read the kit before you share it. "
        "Nothing in a kit is a true statement about a guest."
    )


def run(ctx: Ctx):
    st.markdown(THEME_CSS, unsafe_allow_html=True)
    _init()
    st.session_state["_local_sandbox"] = ctx.local_sandbox
    st.session_state["_openai_client"] = ctx.openai_client
    _apply_demo(ctx)
    _restore(ctx)
    if st.session_state.get("_reload_unlock"):
        _load_unlock(ctx)
        st.session_state._reload_unlock = False
    _handle_checkout_return(ctx)
    _purge_expired(ctx)
    _consume_nav()
    if st.session_state.get("_delete_note"):
        st.success(st.session_state.pop("_delete_note"))
    _sidebar(ctx)
    page = st.session_state.nav
    if page == "Home":
        _home()
    elif page == "Plan the party":
        _plan()
    elif page == "Preview":
        _preview(ctx)
    elif page == "My kits":
        _kits(ctx)
    elif page == "How it's solved":
        _solved()
    elif page == "Disclaimer":
        _disclaimer()
    elif page == "Terms":
        st.markdown(terms_markdown())
    elif page == "Privacy":
        st.markdown(privacy_markdown())
    _footer()
