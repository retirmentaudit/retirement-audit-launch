"""One-time $1.99 Checkout for Student Loan Plan Picker.

These functions do not call Stripe. The app retrieves a Checkout Session and
passes it here. A paid, matching session is not enough to write `unlocks`:
the database function also requires UNLOCK_RECORD_TOKEN, and it writes only
for auth.uid(). Nothing here creates a Stripe product or price.
California and Illinois never reach checkout.
"""

from __future__ import annotations

import hmac
import uuid

from states import residence_gate

PRODUCT = "loan_plan_audit"
PRICE_SECRET = "STRIPE_PRICE_ID_LOANAUDIT"
UNLOCK_TOKEN_SECRET = "UNLOCK_RECORD_TOKEN"
PRICE_CENTS = 199
# Display only. Built from integer cents so the label cannot drift from the recorded fee.
PRICE_LABEL = f"{PRICE_CENTS // 100}.{PRICE_CENTS % 100:02d}"
PUBLIC_APP_URL = "https://loanplanaudit.streamlit.app"
# Top of this Checkout page only. Receipts and the Dashboard business name stay on the account.
CHECKOUT_DISPLAY_NAME = "Student Loan Plan Picker"
CHECKOUT_SUBMIT_MESSAGE = (
    "Student Loan Plan Picker full report. One-time software purchase. "
    "It does not enroll you in a plan or change your loans."
)
# Stable Checkout flow label. The last 8 characters are letters, per the Sessions API guidance.
CHECKOUT_INTEGRATION_ID = "loan_plan_picker_kwmxqprt"
_PLACEHOLDER_APP_URL = "your-streamlit-app-url"

PRICE_SETUP_ERROR = (
    "Setup needed: STRIPE_PRICE_ID_LOANAUDIT is missing. "
    f"Add the Price ID for the existing ${PRICE_LABEL} one-time price (it starts with price_). "
    "Student Loan Plan Picker does not create Stripe products or prices."
)

UNLOCK_TOKEN_SETUP_ERROR = (
    "Setup needed: UNLOCK_RECORD_TOKEN is missing. "
    "Paid unlocks cannot be recorded until that secret matches the digest in private.loan_unlock_gate. "
    "This app does not put the token in the repository."
)


class PriceNotConfigured(ValueError):
    """Raised when checkout is asked to start without STRIPE_PRICE_ID_LOANAUDIT."""


def session_display_params() -> dict:
    """Names for this Checkout Session. The charged Price id is unchanged.

    ``branding_settings.display_name`` overrides the account business name at
    the top of this hosted Checkout page. Stripe still prints the account
    business name on terms, receipts, and other surfaces. That account name
    is a Dashboard setting and is shared with other products on the account.

    The line shown next to the amount is the Product name on the existing
    Price. ``line_items.price`` cannot rename that Product. ``price_data``
    would create a different price, so this app does not send it.
    ``custom_text.submit`` is the per-session line beside the pay button.
    """
    return {
        "branding_settings": {"display_name": CHECKOUT_DISPLAY_NAME},
        "custom_text": {"submit": {"message": CHECKOUT_SUBMIT_MESSAGE}},
        "integration_identifier": CHECKOUT_INTEGRATION_ID,
    }


def _get(obj, key, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def checkout_block_reason(*, state: str | None, agreed_to_terms: bool, price_id: str | None, logged_in: bool) -> str | None:
    """None when checkout may start. Otherwise a stable reason code.

    A blocked state wins over every other reason so the paid button never appears.
    """
    gate = residence_gate(state)
    if gate == "missing":
        return "state_required"
    if gate == "blocked":
        return "state_unavailable"
    if not price_id:
        return "price_missing"
    if not agreed_to_terms:
        return "terms_required"
    if not logged_in:
        return "login_required"
    return None


def resolve_checkout_base(app_url: str | None) -> str:
    """Return URL Stripe should send the buyer back to.

    A missing URL, a non-https URL, or the old placeholder host is replaced
    with the live app. Stripe will not complete a return trip to a placeholder.
    """
    raw = (app_url or "").strip().rstrip("/")
    lowered = raw.lower()
    if not lowered.startswith("https://") or _PLACEHOLDER_APP_URL in lowered:
        return PUBLIC_APP_URL
    return raw


def onetime_checkout_params(
    user_id: str,
    email: str | None,
    price_id: str | None,
    app_url: str,
    state: str | None = None,
) -> dict:
    """Arguments for stripe.checkout.Session.create in payment mode.

    The success URL keeps the literal {CHECKOUT_SESSION_ID} placeholder.
    Stripe replaces it on the way back. Metadata.product keeps this purchase
    off the Retirement Audit profile flag.
    """
    if not user_id:
        raise ValueError("Log in before checkout.")
    if not price_id:
        raise PriceNotConfigured(PRICE_SETUP_ERROR)
    if state is not None and residence_gate(state) != "ok":
        raise ValueError("Checkout is not available for this state of residence.")
    base = resolve_checkout_base(app_url)
    params = {
        "mode": "payment",
        "line_items": [{"price": price_id, "quantity": 1}],
        "success_url": f"{base}?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{base}?checkout=cancel",
        "allow_promotion_codes": True,
        "client_reference_id": str(user_id),
        "metadata": {
            "user_id": str(user_id),
            "email": email or "",
            "purchase": "one_time",
            "product": PRODUCT,
            "price_id": str(price_id),
        },
    }
    params.update(session_display_params())
    if email:
        params["customer_email"] = email
    return params


def session_email(session) -> str | None:
    email = _get(session, "customer_email")
    if email:
        return str(email)
    details = _get(session, "customer_details")
    if details is not None:
        detailed = _get(details, "email")
        if detailed:
            return str(detailed)
    return None


def session_matches_user(session, user_id: str, email: str | None) -> bool:
    """True when this payment belongs to the logged-in user.

    A client_reference_id for someone else is never overridden by a matching email.
    """
    if not user_id:
        return False
    reference = _get(session, "client_reference_id")
    if reference:
        return str(reference) == str(user_id)
    paid_email = session_email(session)
    if email and paid_email and paid_email.strip().lower() == email.strip().lower():
        return True
    metadata = _get(session, "metadata") or {}
    meta_user = _get(metadata, "user_id")
    if meta_user and str(meta_user) == str(user_id):
        return True
    return False


def session_price_ids(session) -> list[str]:
    """Price ids on expanded line items, in order. Metadata is separate."""
    found = []
    line_items = _get(session, "line_items")
    data = _get(line_items, "data") if line_items is not None else None
    if not isinstance(data, list):
        return found
    for item in data:
        price = _get(item, "price")
        if isinstance(price, str) and price:
            found.append(price)
            continue
        price_id = _get(price, "id") if price is not None else None
        if price_id:
            found.append(str(price_id))
    return found


def price_matches(session, expected_price_id: str | None) -> bool:
    """True only when the session's price is the configured Price ID.

    Expanded line items win. A metadata price that disagrees with them is a mismatch.
    A session with no price at all does not match.
    """
    if not expected_price_id:
        return False
    expected = str(expected_price_id)
    metadata = _get(session, "metadata") or {}
    meta_price = str(_get(metadata, "price_id") or "")
    line_prices = session_price_ids(session)
    if line_prices:
        if expected not in line_prices:
            return False
        if meta_price and meta_price != expected:
            return False
        return True
    return meta_price == expected


def fulfillment_decision(
    session,
    user_id: str | None,
    email: str | None,
    existing: dict | None,
    now_iso: str,
    expected_price_id: str | None,
) -> dict:
    """Decide whether a returned Checkout Session writes an unlocks row.

    The same session id on an existing row produces no further update.
    A Retirement Audit session (no loan_plan_audit product) is rejected.
    """
    if not user_id:
        return {"ok": False, "reason": "login_required", "update": None}

    existing = existing or {}
    session_id = str(_get(session, "id") or "")
    if session_id and existing.get("stripe_checkout_session_id") == session_id and existing.get("product") == PRODUCT:
        return {"ok": True, "reason": "already_unlocked", "update": None}

    if str(_get(session, "payment_status") or "") != "paid":
        return {"ok": False, "reason": "unpaid", "update": None}
    if str(_get(session, "mode") or "") != "payment":
        return {"ok": False, "reason": "not_one_time", "update": None}
    if not session_matches_user(session, user_id, email):
        return {"ok": False, "reason": "user_mismatch", "update": None}

    metadata = _get(session, "metadata") or {}
    product = str(_get(metadata, "product") or "")
    if product != PRODUCT:
        return {"ok": False, "reason": "product_mismatch", "update": None}
    if not price_matches(session, expected_price_id):
        return {"ok": False, "reason": "price_mismatch", "update": None}

    update = {
        "user_id": str(user_id),
        "product": PRODUCT,
        "stripe_checkout_session_id": session_id,
        "paid_at": now_iso,
        "terms_accepted_at": now_iso,
        "amount_cents": PRICE_CENTS,
    }
    customer = _get(session, "customer")
    if isinstance(customer, str) and customer:
        update["stripe_customer_id"] = customer
    return {"ok": True, "reason": "unlocked", "update": update}


def _token_matches(token, configured_token) -> bool:
    if not isinstance(token, str) or not isinstance(configured_token, str):
        return False
    if len(token) < 16 or len(configured_token) < 16:
        return False
    return hmac.compare_digest(token, configured_token)


def unlock_record_decision(
    *,
    caller_id: str | None,
    session_id: str | None,
    token,
    configured_token,
    existing_rows: list[dict] | None,
) -> dict:
    """Same rules as public.record_loan_unlock, without trusting the caller for user_id.

    A wrong or missing token is a forged attempt and does not write.
    A Checkout Session id already stored for someone else does not write.
    The caller can only record a row for caller_id, which the database sets from auth.uid().
    """
    if not caller_id:
        return {"ok": False, "reason": "login_required", "write": False}
    if not _token_matches(token, configured_token):
        return {"ok": False, "reason": "forged", "write": False}
    if not session_id or not str(session_id).startswith("cs_") or len(str(session_id)) < 8:
        return {"ok": False, "reason": "invalid_session", "write": False}
    for row in existing_rows or []:
        if row.get("stripe_checkout_session_id") == session_id and str(row.get("user_id")) != str(caller_id):
            return {"ok": False, "reason": "session_reused", "write": False}
    for row in existing_rows or []:
        if str(row.get("user_id")) == str(caller_id) and row.get("product") == PRODUCT:
            return {"ok": True, "reason": "already_unlocked", "write": False}
    return {"ok": True, "reason": "recorded", "write": True}


def commit_unlock(
    *,
    session,
    user_id: str | None,
    email: str | None,
    existing_rows: list[dict] | None,
    now_iso: str,
    expected_price_id: str | None,
    token,
    configured_token,
) -> dict:
    """Stripe check first. The token check runs only after that passes.

    An unpaid session never reaches the write, even with the recording token.
    """
    own = None
    for row in existing_rows or []:
        if user_id and str(row.get("user_id")) == str(user_id) and row.get("product") == PRODUCT:
            own = row
            break
    decision = fulfillment_decision(session, user_id, email, own, now_iso, expected_price_id)
    if decision["reason"] != "unlocked" or not decision.get("update"):
        return {"ok": decision["ok"], "reason": decision["reason"], "recorded": False, "update": None}
    record = unlock_record_decision(
        caller_id=user_id,
        session_id=decision["update"]["stripe_checkout_session_id"],
        token=token,
        configured_token=configured_token,
        existing_rows=existing_rows,
    )
    if not record["ok"] or not record["write"]:
        return {"ok": record["ok"], "reason": record["reason"], "recorded": False, "update": None}
    return {"ok": True, "reason": "recorded", "recorded": True, "update": decision["update"]}


def cached_checkout_url(cached: dict | None, scenario_sha256: str) -> str | None:
    """Reuse a Checkout URL only for the same scenario. A new hash needs a new session."""
    if not cached:
        return None
    url = cached.get("url")
    if cached.get("sha") == scenario_sha256 and isinstance(url, str) and url.startswith("https://"):
        return url
    return None


def stripe_pay_link(label: str, url: str) -> str:
    """A real anchor opened by the buyer's click, not a script redirect.

    The Streamlit host frame blocks target=_top, so that click never leaves
    the page, and Stripe will not load inside the frame. A new tab is a
    normal link activation, which desktop and mobile browsers allow.
    """
    import html as html_lib

    safe_url = html_lib.escape(url, quote=True)
    safe_label = html_lib.escape(label)
    return (
        f'<a class="pay-link" href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_label}</a>'
    )


def normalize_guest_email(email: str | None) -> str:
    return (email or "").strip().lower()


def guest_checkout_block_reason(*, state: str | None, agreed_to_terms: bool, price_id: str | None) -> str | None:
    """Why a guest cannot open Checkout. Sign-in is not one of the reasons."""
    gate = residence_gate(state)
    if gate == "missing":
        return "state_required"
    if gate == "blocked":
        return "state_unavailable"
    if not price_id:
        return "price_missing"
    if not agreed_to_terms:
        return "terms_required"
    return None


def guest_checkout_params(
    *,
    price_id: str | None,
    app_url: str,
    state: str | None,
    purchase_id: str,
    scenario_sha256: str,
) -> dict:
    """Checkout Session arguments for a buyer who is not signed in.

    Stripe collects the email. The success URL carries only the session id.
    The scenario hash is in Stripe metadata, which the app reads back from Stripe.
    """
    if not price_id:
        raise PriceNotConfigured(PRICE_SETUP_ERROR)
    if not purchase_id or not scenario_sha256 or len(scenario_sha256) != 64:
        raise ValueError("A saved scenario is required before checkout.")
    if state is not None and residence_gate(state) != "ok":
        raise ValueError("Checkout is not available for this state of residence.")
    base = resolve_checkout_base(app_url)
    params = {
        "mode": "payment",
        "line_items": [{"price": price_id, "quantity": 1}],
        "success_url": f"{base}?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{base}?checkout=cancel",
        "allow_promotion_codes": True,
        "client_reference_id": str(purchase_id),
        "metadata": {
            "purchase": "one_time",
            "product": PRODUCT,
            "price_id": str(price_id),
            "guest": "1",
            "purchase_id": str(purchase_id),
            "scenario_sha256": str(scenario_sha256),
        },
    }
    params.update(session_display_params())
    return params


def guest_payment_decision(session, expected_price_id: str | None) -> dict:
    """Decide a guest return from the Stripe session object alone.

    Query-string values are not an argument. A paid session unlocks only the
    purchase id and scenario hash stored on that session by Stripe.
    """
    session_id = str(_get(session, "id") or "")
    if not session_id.startswith("cs_") or len(session_id) < 8:
        return {"ok": False, "reason": "invalid_session"}
    if str(_get(session, "payment_status") or "") != "paid":
        return {"ok": False, "reason": "unpaid"}
    if str(_get(session, "mode") or "") != "payment":
        return {"ok": False, "reason": "not_one_time"}
    metadata = _get(session, "metadata") or {}
    if str(_get(metadata, "product") or "") != PRODUCT:
        return {"ok": False, "reason": "product_mismatch"}
    if str(_get(metadata, "guest") or "") != "1":
        return {"ok": False, "reason": "not_guest"}
    if not price_matches(session, expected_price_id):
        return {"ok": False, "reason": "price_mismatch"}
    purchase_id = str(_get(metadata, "purchase_id") or "")
    scenario_sha256 = str(_get(metadata, "scenario_sha256") or "")
    if not purchase_id or len(scenario_sha256) != 64:
        return {"ok": False, "reason": "missing_purchase"}
    email = normalize_guest_email(session_email(session))
    if not email or "@" not in email:
        return {"ok": False, "reason": "missing_email"}
    reference = str(_get(session, "client_reference_id") or "")
    if reference and reference != purchase_id:
        return {"ok": False, "reason": "reference_mismatch"}
    return {
        "ok": True,
        "reason": "paid",
        "session_id": session_id,
        "purchase_id": purchase_id,
        "scenario_sha256": scenario_sha256,
        "email": email,
    }


class GuestLedger:
    """In-memory twin of the guest-purchase SQL. Tests and the local demo use it.

    A Checkout Session id can be stored once. A second scenario for that id is refused.
    """

    def __init__(self):
        self.rows: dict[str, dict] = {}

    def prepare(self, scenario: dict, scenario_sha256: str, token, configured_token) -> dict:
        if not _token_matches(token, configured_token):
            return {"ok": False, "reason": "forged"}
        if not isinstance(scenario, dict) or len(scenario_sha256 or "") != 64:
            return {"ok": False, "reason": "invalid_scenario"}
        purchase_id = str(uuid.uuid4())
        self.rows[purchase_id] = {
            "id": purchase_id,
            "scenario": scenario,
            "scenario_sha256": scenario_sha256,
            "stripe_checkout_session_id": None,
            "email": None,
            "status": "pending",
        }
        return {"ok": True, "reason": "prepared", "id": purchase_id}

    def claim(
        self,
        purchase_id: str,
        session_id: str,
        email: str,
        scenario_sha256: str,
        token,
        configured_token,
    ) -> dict:
        if not _token_matches(token, configured_token):
            return {"ok": False, "reason": "forged"}
        if not session_id or not str(session_id).startswith("cs_") or len(str(session_id)) < 8:
            return {"ok": False, "reason": "invalid_session"}
        normalized = normalize_guest_email(email)
        if not normalized or "@" not in normalized:
            return {"ok": False, "reason": "missing_email"}
        row = self.rows.get(str(purchase_id))
        if row is None:
            return {"ok": False, "reason": "missing_purchase"}
        if row["scenario_sha256"] != scenario_sha256:
            return {"ok": False, "reason": "scenario_mismatch"}
        for other in self.rows.values():
            if other["id"] != row["id"] and other.get("stripe_checkout_session_id") == session_id:
                return {"ok": False, "reason": "session_reused"}
        if row["status"] == "paid":
            if row.get("stripe_checkout_session_id") == session_id:
                return {"ok": True, "reason": "already_unlocked", "scenario": row["scenario"], "email": row["email"]}
            return {"ok": False, "reason": "session_reused"}
        row["status"] = "paid"
        row["stripe_checkout_session_id"] = session_id
        row["email"] = normalized
        return {"ok": True, "reason": "unlocked", "scenario": row["scenario"], "email": normalized}

    def by_session(self, session_id: str, token, configured_token) -> dict:
        if not _token_matches(token, configured_token):
            return {"ok": False, "reason": "forged"}
        for row in self.rows.values():
            if row.get("status") == "paid" and row.get("stripe_checkout_session_id") == session_id:
                return {
                    "ok": True,
                    "reason": "found",
                    "id": row["id"],
                    "scenario": row["scenario"],
                    "scenario_sha256": row["scenario_sha256"],
                    "email": row["email"],
                }
        return {"ok": False, "reason": "not_found"}

    def by_email(self, email: str, token, configured_token) -> dict:
        if not _token_matches(token, configured_token):
            return {"ok": False, "reason": "forged", "purchases": []}
        normalized = normalize_guest_email(email)
        found = []
        for row in self.rows.values():
            if row.get("status") == "paid" and row.get("email") == normalized:
                found.append(
                    {
                        "id": row["id"],
                        "stripe_checkout_session_id": row["stripe_checkout_session_id"],
                        "scenario": row["scenario"],
                        "scenario_sha256": row["scenario_sha256"],
                        "email": row["email"],
                    }
                )
        if not found:
            return {"ok": False, "reason": "not_found", "purchases": []}
        return {"ok": True, "reason": "found", "purchases": found}
