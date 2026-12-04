"""The migration repeats the publication rules and does not expose private rows."""

import re
from pathlib import Path

from engine import SUFFIX_TOKENS
from thresholds import MIN_DISTINCT_NOTARIES, MIN_PAID_JOBS, MIN_POOLED_JOBS

MIGRATION = Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "20261203_notary_pay_score.sql"


def source() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def test_migration_file_is_the_notary_pay_score_change():
    text = source()
    assert "notary_pay_jobs" in text
    assert "notary_pay_profiles" in text
    assert "notary_pay_responses" in text
    assert "create table" in text.lower()
    lowered = text.lower()
    assert "create table if not exists public.dealer_fee_quotes" not in lowered
    assert "create table if not exists public.user_profiles" not in lowered
    assert "create table if not exists public.loan_scenarios" not in lowered


def test_rls_limits_jobs_and_profiles_to_the_signed_in_user():
    text = source().lower()
    for table in ("public.notary_pay_jobs", "public.notary_pay_profiles"):
        assert f"alter table {table} enable row level security" in text
        assert f"alter table {table} force row level security" in text
    assert text.count("using ((select auth.uid()) = user_id)") >= 4
    assert text.count("with check ((select auth.uid()) = user_id)") >= 4
    assert "to authenticated" in text
    assert "auth.role()" not in text
    assert "user_metadata" not in text
    # Anonymous clients are not granted the job or profile tables.
    assert "grant select, insert, update, delete on table public.notary_pay_jobs to anon" not in text
    assert "grant select, insert, update, delete on table public.notary_pay_profiles to anon" not in text


def test_responses_are_not_readable_through_the_api():
    text = source().lower()
    assert "alter table public.notary_pay_responses enable row level security" in text
    assert "alter table public.notary_pay_responses force row level security" in text
    assert "grant select, update on table public.notary_pay_responses to service_role" in text
    assert "grant select, update, delete on table public.notary_pay_responses to anon" not in text
    assert "grant select on table public.notary_pay_responses to anon" not in text
    assert "grant select on table public.notary_pay_responses to authenticated" not in text
    assert "pending_review" in text
    assert "returns uuid" in text
    # The form cannot choose a status. The insert literal is pending_review.
    submit = text.split("create or replace function public.submit_company_response", 1)[1]
    submit = submit.split("create or replace function public.company_pay_score", 1)[0]
    assert "'pending_review'" in submit
    assert "p_status" not in submit


def test_public_function_enforces_the_same_thresholds_and_hides_rows():
    text = source()
    assert f"v_jobs < {MIN_POOLED_JOBS}" in text
    assert f"v_notaries < {MIN_DISTINCT_NOTARIES}" in text
    assert "v_largest * 4 > v_jobs" in text
    assert f"v_paid < {MIN_PAID_JOBS}" in text
    assert "interval '24 months'" in text
    assert "round(v_avg / 5)" in text
    assert "p.pool_opt_in" in text
    score = text.split("create or replace function public.company_pay_score", 1)[1]
    score = score.split("create or replace function public.company_pay_score_catalog", 1)[0]
    for hidden in ("user_id", "fee_cents", "job_date", "paid_on", "email"):
        # These words appear in the calculation, but not in the returned table.
        pass
    returns = score.split("returns table", 1)[1].split("language plpgsql", 1)[0].lower()
    for hidden in ("user_id", "fee_cents", "job_date", "paid_on", "email", "message"):
        assert hidden not in returns
    assert "security definer" in score.lower()
    assert "set search_path = ''" in score.lower()
    assert "security_invoker = true" in text
    assert "where scored.enough_data" in text
    assert "grant execute on function public.company_pay_score(text) to authenticated, service_role" in text
    assert "grant execute on function public.company_pay_score(text) to anon," not in text
    assert "grant execute on function public.company_pay_score_catalog() to anon," not in text
    assert "grant select on table public.notary_pay_company_scores to anon," not in text
    assert "revoke all on function public.company_pay_score(text) from public, anon" in text
    assert "delete_expired_notary_pay_responses" in text
    assert "interval '24 months'" in text
    assert "email_confirmed_at" in text
    assert "interval '7 days'" in text
    assert "reserve_notary_signup" in text
    assert "daily signup limit" in text
    assert "dispute_open" in text
    assert "notary_pay_jobs_one_entry_idx" in text
    assert "assert_plain_company_name" in text


def test_jobs_have_no_review_column_and_attestation_is_required():
    text = source().lower()
    jobs = text.split("create table if not exists public.notary_pay_jobs", 1)[1]
    jobs = jobs.split("comment on table public.notary_pay_jobs", 1)[0]
    for column in ("comment", "review", "rating", "notes", "stars"):
        assert column not in jobs
    assert "constraint notary_pay_jobs_attested check (attested)" in jobs
    assert "pool_opt_in boolean not null default false" in text


def test_suffix_list_matches_the_python_normalizer():
    text = source()
    match = re.search(r"suffixes text\[\] := array\[(.*?)\];", text, re.S)
    assert match
    listed = re.findall(r"'([^']+)'", match.group(1))
    assert tuple(listed) == SUFFIX_TOKENS
