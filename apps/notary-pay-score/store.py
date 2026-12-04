"""Reads and writes for the signed-in notary, plus the public aggregate calls.

Demo mode uses the same scoring code as the tests. Production asks Postgres,
which applies the thresholds again and does not return other people's rows.
"""

from __future__ import annotations

from datetime import date

from engine import (
    DUPLICATE_JOB_MESSAGE,
    new_profile,
    signup_block_reason,
    signup_daily_limit_message,
    passing_companies,
    response_row,
    score_company,
    suggest_names,
    validate_response,
)


def _data(result) -> list:
    return list(getattr(result, "data", None) or [])


def list_my_jobs(supabase, user_id: str) -> list[dict]:
    result = supabase.table("notary_pay_jobs").select("*").eq("user_id", user_id).execute()
    rows = _data(result)
    rows.sort(key=lambda row: (str(row.get("job_date") or ""), str(row.get("id") or "")), reverse=True)
    return rows


def get_my_profile(supabase, user_id: str, now_iso: str, terms_accepted_at: str | None = None, terms_version: str | None = None) -> dict:
    result = supabase.table("notary_pay_profiles").select("*").eq("user_id", user_id).execute()
    rows = _data(result)
    if rows:
        return rows[0]
    if not terms_accepted_at or not terms_version:
        raise ValueError("Accept the Terms and Privacy Policy to create your account.")
    created = new_profile(user_id, now_iso, terms_accepted_at, terms_version)
    supabase.table("notary_pay_profiles").insert(created).execute()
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
                supabase.table("notary_pay_jobs").update(payload).eq("id", job_id).eq("user_id", user_id).execute()
            )
            saved = _data(result)
            return saved[0] if saved else row
        result = supabase.table("notary_pay_jobs").insert(row).execute()
        saved = _data(result)
        return saved[0] if saved else row
    except ValueError:
        raise
    except Exception as exc:
        if _duplicate_error(exc):
            raise ValueError(DUPLICATE_JOB_MESSAGE) from exc
        raise


def delete_job(supabase, user_id: str, job_id: str) -> None:
    supabase.table("notary_pay_jobs").delete().eq("id", job_id).eq("user_id", user_id).execute()


def reserve_signup(supabase, email: str, *, local_sandbox: bool) -> None:
    reason = signup_block_reason(email)
    if reason:
        raise ValueError(reason)
    clean = email.strip().lower()
    if local_sandbox:
        rows = _data(supabase.table("notary_pay_signups").select("*").execute())
        if any(str(row.get("email") or "").lower() == clean for row in rows):
            raise ValueError("That email already has an account.")
        limited = signup_daily_limit_message(len(rows))
        if limited:
            raise ValueError(limited)
        supabase.table("notary_pay_signups").insert({"email": clean}).execute()
        return
    supabase.rpc("reserve_notary_signup", {"p_email": clean}).execute()


def set_pool_opt_in(supabase, user_id: str, opted_in: bool, now_iso: str) -> None:
    supabase.table("notary_pay_profiles").update(
        {"pool_opt_in": bool(opted_in), "pool_opt_in_updated_at": now_iso, "updated_at": now_iso}
    ).eq("user_id", user_id).execute()


def delete_my_data(supabase, user_id: str) -> None:
    supabase.table("notary_pay_jobs").delete().eq("user_id", user_id).execute()
    supabase.table("notary_pay_profiles").delete().eq("user_id", user_id).execute()


def _local_score(supabase, company_key: str, as_of: date) -> dict:
    jobs = _data(supabase.table("notary_pay_jobs").select("*").execute())
    profiles = _data(supabase.table("notary_pay_profiles").select("*").execute())
    return score_company(jobs, profiles, company_key, as_of).as_public_dict()


def public_score(supabase, company_key: str, *, local_sandbox: bool, as_of: date) -> dict:
    if local_sandbox:
        return _local_score(supabase, company_key, as_of)
    result = supabase.rpc("company_pay_score", {"p_company_key": company_key}).execute()
    rows = _data(result)
    if not rows:
        return score_company([], [], company_key, as_of).as_public_dict()
    return rows[0]


def company_suggestions(supabase, query: str, user_id: str | None, *, local_sandbox: bool, as_of: date) -> list[str]:
    own = list_my_jobs(supabase, user_id) if user_id else []
    if local_sandbox:
        jobs = _data(supabase.table("notary_pay_jobs").select("*").execute())
        profiles = _data(supabase.table("notary_pay_profiles").select("*").execute())
        public = passing_companies(jobs, profiles, as_of)
        return suggest_names(query, public, own)
    result = supabase.rpc("search_company_names", {"p_query": query}).execute()
    labels = [row.get("display_name") for row in _data(result) if row.get("display_name")]
    from engine import PublicScore

    public = [
        PublicScore(row.get("company_key") or "", row.get("display_name"), True, None, None, None, None, None, None)
        for row in _data(result)
    ]
    # Prefer the shared suggester so a notary's own names are included too.
    return suggest_names(query, public, own) or labels


def submit_company_response(supabase, *, company_name: str, contact_email: str, message: str, submitted_by: str | None, now_iso: str, local_sandbox: bool) -> str:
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
        saved = _data(supabase.table("notary_pay_responses").insert(row).execute())
        return str(saved[0].get("id"))
    result = supabase.rpc(
        "submit_company_response",
        {
            "p_company_name": company_name.strip(),
            "p_contact_email": contact_email.strip(),
            "p_message": message.strip(),
        },
    ).execute()
    data = getattr(result, "data", None)
    return str(data)
