"""Reads and writes for the signed-in notary, plus the public aggregate calls.

Demo mode uses the same scoring code as the tests. Production asks Postgres,
which applies the thresholds again and does not return other people's rows.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import date

from engine import (
    DUPLICATE_JOB_MESSAGE,
    PublicScore,
    new_profile,
    normalize_account_email,
    passing_companies,
    personal_company_score,
    response_row,
    score_company,
    suggest_names,
    validate_response,
)
from pooling import POOLING_ENABLED


class TermsRequired(Exception):
    """The account has no stored Terms acceptance yet."""


class PoolingDisabled(RuntimeError):
    """Combined figures are switched off. The call does not read other notaries' jobs."""


def _data(result) -> list:
    return list(getattr(result, "data", None) or [])


def list_my_jobs(supabase, user_id: str) -> list[dict]:
    result = supabase.table("paidspan_jobs").select("*").eq("user_id", user_id).execute()
    rows = _data(result)
    rows.sort(key=lambda row: (str(row.get("job_date") or ""), str(row.get("id") or "")), reverse=True)
    return rows


def _stored_terms(supabase, local_sandbox: bool):
    if local_sandbox or not hasattr(supabase, "rpc"):
        return None, None
    try:
        result = supabase.rpc("my_signup_terms", {}).execute()
    except Exception:
        return None, None
    rows = _data(result)
    if not rows:
        return None, None
    return rows[0].get("terms_accepted_at"), rows[0].get("terms_version")


def get_my_profile(supabase, user_id: str, now_iso: str, terms_accepted_at: str | None = None, terms_version: str | None = None, *, local_sandbox: bool = False) -> dict:
    result = supabase.table("paidspan_profiles").select("*").eq("user_id", user_id).execute()
    rows = _data(result)
    accepted = terms_accepted_at
    version = terms_version
    if not accepted or not version:
        stored_at, stored_version = _stored_terms(supabase, local_sandbox)
        accepted = accepted or stored_at
        version = version or stored_version
    if rows:
        row = rows[0]
        if row.get("terms_accepted_at") and row.get("terms_version"):
            return row
        if accepted and version:
            supabase.table("paidspan_profiles").update(
                {"terms_accepted_at": accepted, "terms_version": version, "updated_at": now_iso}
            ).eq("user_id", user_id).execute()
            row["terms_accepted_at"] = accepted
            row["terms_version"] = version
            return row
        raise TermsRequired()
    if not accepted or not version:
        raise TermsRequired()
    created = new_profile(user_id, now_iso, accepted, version)
    supabase.table("paidspan_profiles").insert(created).execute()
    return created


def _duplicate_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "23505" in text or "duplicate" in text or "unique" in text


def save_job(supabase, row: dict) -> dict:
    try:
        if row.get("id"):
            job_id = row["id"]
            user_id = row["user_id"]
            payload = {key: value for key, value in row.items() if key != "id"}
            result = (
                supabase.table("paidspan_jobs").update(payload).eq("id", job_id).eq("user_id", user_id).execute()
            )
            saved = _data(result)
            return saved[0] if saved else row
        result = supabase.table("paidspan_jobs").insert(row).execute()
        saved = _data(result)
        return saved[0] if saved else row
    except ValueError:
        raise
    except Exception as exc:
        if _duplicate_error(exc):
            raise ValueError(DUPLICATE_JOB_MESSAGE) from exc
        raise


def delete_job(supabase, user_id: str, job_id: str) -> None:
    supabase.table("paidspan_jobs").delete().eq("id", job_id).eq("user_id", user_id).execute()


# Used only when PAIDSPAN_LOCAL_DEMO is on and no pepper is configured.
# Production refuses to hash without PAIDSPAN_HASH_PEPPER.
_LOCAL_DEMO_PEPPER = "local-demo-pepper-not-for-production"


def hash_pepper(*, local_sandbox: bool) -> str:
    pepper = os.environ.get("PAIDSPAN_HASH_PEPPER", "").strip()
    if len(pepper) >= 16:
        return pepper
    if local_sandbox:
        return _LOCAL_DEMO_PEPPER
    raise ValueError("Set PAIDSPAN_HASH_PEPPER before recording attempts.")


def attempt_hmac(value: str, *, local_sandbox: bool) -> str | None:
    text = str(value or "").strip().lower()
    if not text:
        return None
    key = hash_pepper(local_sandbox=local_sandbox).encode("utf-8")
    return hmac.new(key, text.encode("utf-8"), hashlib.sha256).hexdigest()


def record_attempt(supabase, action: str, ip: str, email: str | None, *, local_sandbox: bool) -> None:
    """Record a signup or correction attempt.

    The caller passes the raw IP and email. This process HMACs them for the
    local demo. Production sends the raw values to Postgres, which HMACs them
    with the database pepper and does not accept a precomputed digest.
    """
    if action not in {"signup", "response"}:
        raise ValueError("Not allowed.")
    if local_sandbox:
        ip_hash = attempt_hmac(ip, local_sandbox=True)
        email_hash = attempt_hmac(email or "", local_sandbox=True)
        if not ip_hash:
            raise ValueError("Not allowed.")
        rows = _data(supabase.table("paidspan_attempts").select("*").execute())
        ip_hits = [row for row in rows if row.get("action") == action and row.get("ip_hash") == ip_hash]
        email_hits = [
            row for row in rows
            if email_hash and row.get("action") == action and row.get("email_hash") == email_hash
        ]
        if len(ip_hits) >= 5 or len(email_hits) >= 5:
            raise ValueError("Too many attempts. Wait and try again.")
        supabase.table("paidspan_attempts").insert(
            {"action": action, "ip_hash": ip_hash, "email_hash": email_hash}
        ).execute()
        return
    hash_pepper(local_sandbox=False)
    supabase.rpc(
        "record_paidspan_attempt",
        {"p_action": action, "p_ip": ip, "p_email": email},
    ).execute()


def set_pool_opt_in(supabase, user_id: str, opted_in: bool, now_iso: str) -> None:
    if not POOLING_ENABLED:
        raise PoolingDisabled("Pooling is not available in this version. A later version needs a fresh opt-in.")
    supabase.table("paidspan_profiles").update(
        {"pool_opt_in": bool(opted_in), "pool_opt_in_updated_at": now_iso, "updated_at": now_iso}
    ).eq("user_id", user_id).execute()


def delete_my_data(supabase, user_id: str) -> None:
    profiles = _data(supabase.table("paidspan_profiles").select("*").eq("user_id", user_id).execute())
    email = normalize_account_email(profiles[0].get("email")) if profiles and profiles[0].get("email") else None
    supabase.table("paidspan_jobs").delete().eq("user_id", user_id).execute()
    supabase.table("paidspan_signups").delete().eq("user_id", user_id).execute()
    if email:
        supabase.table("paidspan_signups").delete().eq("normalized_email", email).execute()
    supabase.table("paidspan_profiles").delete().eq("user_id", user_id).execute()


def _local_score(supabase, company_key: str, as_of: date) -> dict:
    jobs = _data(supabase.table("paidspan_jobs").select("*").execute())
    profiles = _data(supabase.table("paidspan_profiles").select("*").execute())
    return score_company(jobs, profiles, company_key, as_of).as_public_dict()


def my_company_score(supabase, user_id: str, company_key: str, as_of: date) -> dict:
    """Score one company from the signed-in notary's own rows.

    list_my_jobs filters on user_id. Postgres RLS also limits paidspan_jobs
    to auth.uid(), so another notary's rows are not in this result.
    """
    jobs = list_my_jobs(supabase, user_id)
    return personal_company_score(jobs, company_key, as_of, user_id)


def public_score(supabase, company_key: str, *, local_sandbox: bool, as_of: date) -> dict:
    if not POOLING_ENABLED:
        raise PoolingDisabled("Combined figures are not available in this version.")
    if local_sandbox:
        return _local_score(supabase, company_key, as_of)
    result = supabase.rpc("paidspan_score", {"p_company_key": company_key}).execute()
    rows = _data(result)
    if not rows:
        return score_company([], [], company_key, as_of).as_public_dict()
    return rows[0]


def company_suggestions(supabase, query: str, user_id: str | None, *, local_sandbox: bool, as_of: date) -> list[str]:
    own = list_my_jobs(supabase, user_id) if user_id else []
    if not POOLING_ENABLED:
        return suggest_names(query, [], own)
    if local_sandbox:
        jobs = _data(supabase.table("paidspan_jobs").select("*").execute())
        profiles = _data(supabase.table("paidspan_profiles").select("*").execute())
        public = passing_companies(jobs, profiles, as_of)
        return suggest_names(query, public, own)
    result = supabase.rpc("search_paidspan_companies", {"p_query": query}).execute()
    labels = [row.get("display_name") for row in _data(result) if row.get("display_name")]
    public = [
        PublicScore(
            row.get("company_key") or "",
            row.get("display_name"),
            True,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        for row in _data(result)
    ]
    # Prefer the shared suggester so a notary's own names are included too.
    return suggest_names(query, public, own) or labels


def submit_paidspan_response(supabase, *, company_name: str, contact_email: str, message: str, submitted_by: str | None, now_iso: str, local_sandbox: bool) -> str:
    errors = validate_response(company_name=company_name, contact_email=contact_email, message=message)
    if errors:
        raise ValueError(errors[0])
    if local_sandbox:
        row = response_row(
            company_name=company_name,
            contact_email=contact_email,
            message=message,
            submitted_by=submitted_by,
            now_iso=now_iso,
        )
        saved = _data(supabase.table("paidspan_responses").insert(row).execute())
        return str(saved[0].get("id"))
    result = supabase.rpc(
        "submit_paidspan_response",
        {
            "p_company_name": company_name.strip(),
            "p_contact_email": contact_email.strip(),
            "p_message": message.strip(),
        },
    ).execute()
    data = getattr(result, "data", None)
    return str(data)
