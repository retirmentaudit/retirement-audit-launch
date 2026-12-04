"""The migration's function and policies enforce the same gates as the app.

Skipped when a local Postgres server is not available to this user.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from engine import score_company

MIGRATION = Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "20261204_paidspan.sql"
DB = "paidspan_score_test"
USER_A = "11111111-1111-1111-1111-111111111111"
USER_B = "22222222-2222-2222-2222-222222222222"
USER_C = "33333333-3333-3333-3333-333333333333"
USER_D = "44444444-4444-4444-4444-444444444444"
USER_E = "55555555-5555-5555-5555-555555555555"

PREAMBLE = r"""
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon nologin; end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated nologin; end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role nologin bypassrls; end if;
  if not exists (select 1 from pg_roles where rolname = 'notary_tester') then create role notary_tester nologin; end if;
end $$;
grant anon to notary_tester;
grant authenticated to notary_tester;
select pg_terminate_backend(pid) from pg_stat_activity
  where datname = 'paidspan_score_test' and pid <> pg_backend_pid();
drop database if exists paidspan_score_test;
create database paidspan_score_test;
"""

STUB = r"""
create schema if not exists auth;
create table if not exists auth.users (
  id uuid primary key,
  email text,
  email_confirmed_at timestamptz,
  created_at timestamptz not null default now(),
  raw_user_meta_data jsonb
);
create or replace function auth.uid()
returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid;
$$;
grant usage on schema auth to anon, authenticated, service_role;
grant usage on schema public to anon, authenticated, service_role;
"""


def _psql(sql: str, database: str = "postgres", expect_ok: bool = True) -> subprocess.CompletedProcess:
    if shutil.which("sudo") is None or shutil.which("psql") is None:
        pytest.skip("psql is not available")
    return subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-d", database, "-v", "ON_ERROR_STOP=1", "-t", "-A"],
        input=sql,
        text=True,
        capture_output=True,
    )


@pytest.fixture(scope="module")
def database():
    probe = _psql("select 1;")
    if probe.returncode != 0:
        pytest.skip(probe.stderr.strip() or "local Postgres is not available")
    created = _psql(PREAMBLE)
    assert created.returncode == 0, created.stderr
    stub = _psql(STUB, DB)
    assert stub.returncode == 0, stub.stderr
    applied = subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-d", DB, "-v", "ON_ERROR_STOP=1", "-f", str(MIGRATION)],
        text=True,
        capture_output=True,
    )
    assert applied.returncode == 0, applied.stderr
    yield
    _psql("drop database if exists paidspan_score_test;")


def _query(sql: str) -> str:
    result = _psql(sql, DB)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _as_notary(sql: str, user_id: str = USER_A) -> str:
    wrapped = f"""
    set session authorization notary_tester;
    set role authenticated;
    select set_config('request.jwt.claim.sub', '{user_id}', false);
    {sql}
    """
    return _query(wrapped).splitlines()[-1]


def test_sql_score_matches_python_and_hides_a_small_sample(database):
    today = date.today()
    users = [USER_A, USER_B, USER_C, USER_D, USER_E]
    py_jobs = []
    value_rows = []
    for index, user in enumerate(users):
        for copy in range(2):
            job_day = today - timedelta(days=40 + index * 4 + copy)
            paid = job_day + timedelta(days=12)
            fee = 10000 + index * 10 + copy
            value_rows.append(
                f"('{user}', 'Acme Signing', 'wrong', '{job_day.isoformat()}', {fee}, '{paid.isoformat()}', true)"
            )
            py_jobs.append(
                {
                    "user_id": user,
                    "company_name": "Acme Signing",
                    "company_key": "acme signing",
                    "job_date": job_day.isoformat(),
                    "paid_on": paid.isoformat(),
                    "fee_cents": fee,
                }
            )
        filler_day = today - timedelta(days=15)
        value_rows.append(
            f"('{user}', 'Other Co', 'other', '{filler_day.isoformat()}', {20000 + index}, '{(filler_day + timedelta(days=2)).isoformat()}', true)"
        )
        py_jobs.append(
            {
                "user_id": user,
                "company_name": "Other Co",
                "company_key": "other co",
                "job_date": filler_day.isoformat(),
                "paid_on": (filler_day + timedelta(days=2)).isoformat(),
                "fee_cents": 20000 + index,
            }
        )
    value_rows.append(
        f"('{USER_A}', 'Birch Lane Signings', 'x', '{(today - timedelta(days=10)).isoformat()}', 8000, '{(today - timedelta(days=5)).isoformat()}', true)"
    )
    value_rows.append(
        f"('{USER_B}', 'Birch Lane Signings', 'x', '{(today - timedelta(days=12)).isoformat()}', 8500, null, true)"
    )
    user_list = ", ".join(
        f"('{user}', '{user[:8]}@example.com', now() - interval '30 days', now() - interval '30 days')"
        for user in users
    )
    profile_list = ", ".join(f"('{user}', true)" for user in users)
    _query(
        f"""
        insert into auth.users (id, email, email_confirmed_at, created_at) values {user_list};
        insert into public.paidspan_profiles (user_id, pool_opt_in) values {profile_list};
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values {", ".join(value_rows)};
        """
    )
    keys = _query("select string_agg(distinct company_key, ',' order by company_key) from public.paidspan_jobs;")
    assert keys == "acme signing,birch lane signings,other co"
    _query(
        """
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values
          ('%s', 'Acme Signing, LLC', 'wrong', current_date - 3, 7000, current_date - 1, true);
        """
        % USER_A
    )
    separated = _query(
        "select company_key from public.paidspan_jobs where fee_cents = 7000;"
    )
    assert separated == "acme signing llc"

    jobs = []
    profiles = [
        {
            "user_id": user,
            "pool_opt_in": True,
            "email_verified": True,
            "created_at": (today - timedelta(days=30)).isoformat(),
        }
        for user in users
    ]
    expected = score_company(py_jobs, profiles, "acme signing", today)
    assert expected.enough_data is True
    row = _as_notary(
        """
        select enough_data::text || '|' || coalesce(avg_days_to_pay::text, '') || '|' ||
               coalesce(paid_within_30_pct::text, '') || '|' ||
               coalesce(paid_within_60_pct::text, '') || '|' ||
               coalesce(paid_within_90_pct::text, '') || '|' ||
               coalesce(unpaid_past_90_pct::text, '') || '|' ||
               coalesce(sample_bucket, '') || '|' || coalesce(paid_sample_bucket, '') || '|' ||
               coalesce(display_name, '')
        from public.paidspan_score('acme signing');
        """
    )
    assert row == "|".join(
        [
            "true",
            str(expected.avg_days_to_pay),
            str(expected.paid_within_30_pct),
            str(expected.paid_within_60_pct),
            str(expected.paid_within_90_pct),
            str(expected.unpaid_past_90_pct),
            expected.sample_bucket or "",
            expected.paid_sample_bucket or "",
            expected.display_name or "",
        ]
    )
    hidden = _as_notary(
        """
        select enough_data::text || '|' ||
               coalesce(avg_days_to_pay::text, 'null') || '|' ||
               coalesce(sample_bucket, 'null') || '|' ||
               coalesce(display_name, 'null')
        from public.paidspan_score('birch lane signings');
        """
    )
    assert hidden == "false|null|null|null"
    catalog = _as_notary("select company_key from public.paidspan_company_scores order by 1;")
    assert "acme signing" in catalog


def test_opt_out_removes_the_notary_inside_postgres(database):
    _query(
        f"""
        update public.paidspan_profiles set pool_opt_in = false
        where user_id = '{USER_C}';
        """
    )
    hidden = _as_notary(
        """
        select enough_data::text || '|' || coalesce(avg_days_to_pay::text, 'null')
        from public.paidspan_score('acme signing');
        """
    )
    assert hidden == "false|null"


def test_a_notary_sees_only_their_rows_and_cannot_forge_one(database):
    visible = _query(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{USER_A}', false);
        select count(*)::text from public.paidspan_jobs;
        """
    )
    # set_config prints the uuid, then the count. Keep the last line.
    assert visible.splitlines()[-1] == "5"
    forged = _query(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{USER_A}', false);
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values ('{USER_B}', 'Harbor Desk, Inc.', 'nope', current_date - 4, 5000, null, true);
        """
    )
    assert "INSERT" in forged or forged
    harbor = _as_notary(
        """
        select user_id::text || '|' || company_key
        from public.paidspan_jobs
        where fee_cents = 5000;
        """
    )
    assert harbor == f"{USER_A}|harbor desk inc"
    updated = _query(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{USER_A}', false);
        with changed as (
          update public.paidspan_jobs set fee_cents = 1
          where user_id = '{USER_B}'
          returning 1
        )
        select count(*)::text from changed;
        """
    )
    assert updated.splitlines()[-1] == "0"


def test_anon_cannot_read_figures_jobs_or_responses(database):
    for statement in (
        "select * from public.paidspan_score('acme signing');",
        "select * from public.paidspan_score_catalog();",
        "select * from public.paidspan_company_scores;",
        "select count(*) from public.paidspan_jobs;",
    ):
        denied = _psql(f"set role anon; {statement}", DB)
        assert denied.returncode != 0, statement
        assert "permission denied" in denied.stderr
    denied_responses = _psql("set role anon; select count(*) from public.paidspan_responses;", DB)
    assert denied_responses.returncode != 0
    assert "permission denied" in denied_responses.stderr
    denied_auth = _psql(
        "set session authorization notary_tester; set role authenticated; select count(*) from public.paidspan_responses;",
        DB,
    )
    assert denied_auth.returncode != 0
    saved = _query(
        """
        set role anon;
        select public.submit_paidspan_response(
          'Acme Signing, LLC', 'ops@example.com', 'Please look at the August jobs.'
        );
        """
    )
    assert len(saved.splitlines()[-1]) >= 32
    stored = _query(
        "select status || '|' || company_key from public.paidspan_responses;"
    )
    assert stored == "pending_review|acme signing llc"
    refused = _psql(
        """
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '%s', false);
        insert into public.paidspan_jobs
          (company_name, company_key, job_date, fee_cents, attested)
        values ('Nope LLC', 'nope', current_date, 100, false);
        """
        % USER_A,
        DB,
    )
    assert refused.returncode != 0
    assert "attestation is required" in refused.stderr


def test_plain_names_duplicates_and_twelve_month_deletion(database):
    blocked = _psql(
        f"""
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values ('{USER_A}', 'Acme Scam LLC', 'x', current_date - 1, 100, null, true);
        """,
        DB,
    )
    assert blocked.returncode != 0
    assert "plain company name" in blocked.stderr
    first = _psql(
        f"""
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values ('{USER_E}', 'Plain Name Co', 'x', current_date - 2, 2222, null, true);
        """,
        DB,
    )
    assert first.returncode == 0, first.stderr
    duplicate = _psql(
        f"""
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values ('{USER_E}', 'Plain Name Co', 'nope', current_date - 2, 2222, null, true);
        """,
        DB,
    )
    assert duplicate.returncode != 0
    assert "duplicate" in duplicate.stderr.lower() or "unique" in duplicate.stderr.lower()
    _query(
        """
        insert into public.paidspan_responses
          (company_name, company_key, contact_email, message, status, dispute_open, closed_at)
        values
          ('Acme', 'acme', 'old@example.com', 'old request text here', 'closed', false, now() - interval '25 months'),
          ('Acme', 'acme', 'keep@example.com', 'keep this request please', 'closed', true, now() - interval '25 months'),
          ('Acme', 'acme', 'new@example.com', 'recent closed request', 'closed', false, now() - interval '1 month');
        """
    )
    removed = _query("select public.delete_expired_paidspan_responses();")
    assert removed.splitlines()[-1] == "1"
    kept = _query(
        """
        select string_agg(contact_email, ',' order by contact_email)
        from public.paidspan_responses
        where contact_email in ('old@example.com', 'keep@example.com', 'new@example.com');
        """
    )
    assert kept == "keep@example.com,new@example.com"
    denied_reserve = _psql("select public.reserve_signing_signup('person@example.com');", DB)
    assert denied_reserve.returncode != 0
    disposable = _psql(
        """
        insert into auth.users (id, email, email_confirmed_at, created_at)
        values ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'person@mailinator.com', now(), now() - interval '30 days');
        """,
        DB,
    )
    assert disposable.returncode != 0
    assert "regular email" in disposable.stderr
    first_gmail = _psql(
        """
        insert into auth.users (id, email, created_at)
        values ('cccccccc-cccc-cccc-cccc-cccccccccccc', 'a.b+tag@gmail.com', now() - interval '30 days');
        """,
        DB,
    )
    assert first_gmail.returncode == 0, first_gmail.stderr
    gmail = _psql(
        """
        insert into auth.users (id, email, created_at)
        values ('dddddddd-dddd-dddd-dddd-dddddddddddd', 'ab@gmail.com', now() - interval '30 days');
        """,
        DB,
    )
    assert gmail.returncode != 0
    assert "already has an account" in gmail.stderr
    existing = int(_query("select count(*) from auth.users where created_at >= now() - interval '1 day';") or "0")
    need = max(0, 50 - existing)
    if need:
        _query(
            f"""
            insert into auth.users (id, email, email_confirmed_at, created_at)
            select extensions.gen_random_uuid(), 'flood' || g || '@example.com', now(), now()
            from generate_series(1, {need}) as g;
            """
        )
    capped = _psql(
        """
        insert into auth.users (id, email, email_confirmed_at, created_at)
        values ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'one-more@example.com', now(), now());
        """,
        DB,
    )
    assert capped.returncode != 0
    assert "daily signup limit" in capped.stderr
    stale = _query(
        """
        insert into public.paidspan_signups (email, normalized_email, consumed_at, created_at)
        values ('stale@example.com', 'stale@example.com', null, now() - interval '2 hours');
        select public.delete_expired_paidspan_responses();
        select count(*) from public.paidspan_signups where normalized_email = 'stale@example.com';
        """
    )
    assert stale.splitlines()[-1] == "0"


def test_unconfirmed_caller_cannot_score_or_insert_a_job(database):
    user = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"
    _query(
        """
        update auth.users
        set created_at = now() - interval '2 days'
        where created_at >= now() - interval '1 day';
        """
    )
    _query(
        f"""
        insert into auth.users (id, email, email_confirmed_at, created_at)
        values ('{user}', 'pending@example.com', null, now() - interval '30 days');
        """
    )
    score = _psql(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{user}', false);
        select public.paidspan_score('acme signing');
        """,
        DB,
    )
    assert score.returncode != 0
    assert "confirm your email" in score.stderr
    job = _psql(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{user}', false);
        insert into public.paidspan_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values ('{user}', 'Plain Name Co', 'plain', current_date - 1, 1000, null, true);
        """,
        DB,
    )
    assert job.returncode != 0
    assert "confirm your email" in job.stderr
