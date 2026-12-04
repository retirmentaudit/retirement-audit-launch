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

MIGRATION = Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "20261203_notary_pay_score.sql"
DB = "notary_pay_score_test"
USER_A = "11111111-1111-1111-1111-111111111111"
USER_B = "22222222-2222-2222-2222-222222222222"
USER_C = "33333333-3333-3333-3333-333333333333"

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
  where datname = 'notary_pay_score_test' and pid <> pg_backend_pid();
drop database if exists notary_pay_score_test;
create database notary_pay_score_test;
"""

STUB = r"""
create schema if not exists auth;
create table if not exists auth.users (id uuid primary key);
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
    _psql("drop database if exists notary_pay_score_test;")


def _query(sql: str) -> str:
    result = _psql(sql, DB)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_sql_score_matches_python_and_hides_a_small_sample(database):
    today = date.today()
    _query(
        f"""
        insert into auth.users (id) values ('{USER_A}'), ('{USER_B}'), ('{USER_C}');
        insert into public.notary_pay_profiles (user_id, pool_opt_in) values
          ('{USER_A}', true), ('{USER_B}', true), ('{USER_C}', true);
        insert into public.notary_pay_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values
          ('{USER_A}', 'Acme Signing, LLC', 'wrong', current_date - 20, 10000, current_date - 10, true),
          ('{USER_A}', 'ACME SIGNING INC.', 'wrong', current_date - 40, 10000, current_date - 20, true),
          ('{USER_B}', 'Acme Signing', 'wrong', current_date - 20, 11000, current_date - 10, true),
          ('{USER_B}', 'Acme Signing', 'wrong', current_date - 40, 11000, current_date - 20, true),
          ('{USER_C}', 'Acme Signing L.L.C.', 'wrong', current_date - 15, 12000, current_date - 5, true),
          ('{USER_C}', 'Acme Signing', 'wrong', current_date - 200, 9000, null, true),
          ('{USER_A}', 'Birch Lane Signings', 'x', current_date - 10, 8000, current_date - 5, true),
          ('{USER_B}', 'Birch Lane Signings', 'x', current_date - 12, 8000, null, true);
        """
    )
    keys = _query("select string_agg(distinct company_key, ',' order by company_key) from public.notary_pay_jobs;")
    assert keys == "acme signing,birch lane signings"

    jobs = []
    profiles = [
        {"user_id": USER_A, "pool_opt_in": True},
        {"user_id": USER_B, "pool_opt_in": True},
        {"user_id": USER_C, "pool_opt_in": True},
    ]
    specs = [
        (USER_A, "Acme Signing, LLC", 20, 10, 10000),
        (USER_A, "ACME SIGNING INC.", 40, 20, 10000),
        (USER_B, "Acme Signing", 20, 10, 11000),
        (USER_B, "Acme Signing", 40, 20, 11000),
        (USER_C, "Acme Signing L.L.C.", 15, 5, 12000),
        (USER_C, "Acme Signing", 200, None, 9000),
    ]
    for user, name, job_ago, paid_ago, fee in specs:
        paid = None if paid_ago is None else (today - timedelta(days=paid_ago)).isoformat()
        jobs.append(
            {
                "user_id": user,
                "company_name": name,
                "company_key": "acme signing",
                "job_date": (today - timedelta(days=job_ago)).isoformat(),
                "paid_on": paid,
                "fee_cents": fee,
            }
        )
    expected = score_company(jobs, profiles, "acme signing", today)
    row = _query(
        """
        select enough_data::text || '|' || coalesce(avg_days_to_pay::text, '') || '|' ||
               coalesce(paid_within_30_pct::text, '') || '|' ||
               coalesce(paid_within_60_pct::text, '') || '|' ||
               coalesce(paid_within_90_pct::text, '') || '|' ||
               coalesce(unpaid_past_90_pct::text, '') || '|' ||
               coalesce(sample_bucket, '') || '|' || coalesce(display_name, '')
        from public.company_pay_score('acme signing');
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
            expected.display_name or "",
        ]
    )
    hidden = _query(
        """
        select enough_data::text || '|' ||
               coalesce(avg_days_to_pay::text, 'null') || '|' ||
               coalesce(sample_bucket, 'null') || '|' ||
               coalesce(display_name, 'null')
        from public.company_pay_score('birch lane signings');
        """
    )
    assert hidden == "false|null|null|null"
    catalog = _query("select company_key from public.notary_pay_company_scores order by 1;")
    assert catalog == "acme signing"


def test_opt_out_removes_the_notary_inside_postgres(database):
    _query(
        f"""
        update public.notary_pay_profiles set pool_opt_in = false
        where user_id = '{USER_C}';
        """
    )
    hidden = _query(
        """
        select enough_data::text || '|' || coalesce(avg_days_to_pay::text, 'null')
        from public.company_pay_score('acme signing');
        """
    )
    assert hidden == "false|null"


def test_a_notary_sees_only_their_rows_and_cannot_forge_one(database):
    visible = _query(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{USER_A}', false);
        select count(*)::text from public.notary_pay_jobs;
        """
    )
    # set_config prints the uuid, then the count. Keep the last line.
    assert visible.splitlines()[-1] == "3"
    forged = _query(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{USER_A}', false);
        insert into public.notary_pay_jobs
          (user_id, company_name, company_key, job_date, fee_cents, paid_on, attested)
        values ('{USER_B}', 'Harbor Desk, Inc.', 'nope', current_date - 4, 5000, null, true);
        select user_id::text || '|' || company_key
        from public.notary_pay_jobs
        where company_key = 'harbor desk';
        """
    )
    assert forged.splitlines()[-1] == f"{USER_A}|harbor desk"
    updated = _query(
        f"""
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '{USER_A}', false);
        with changed as (
          update public.notary_pay_jobs set fee_cents = 1
          where user_id = '{USER_B}'
          returning 1
        )
        select count(*)::text from changed;
        """
    )
    assert updated.splitlines()[-1] == "0"


def test_anon_can_read_figures_but_not_jobs_or_responses(database):
    denied_jobs = _psql("set role anon; select count(*) from public.notary_pay_jobs;", DB)
    assert denied_jobs.returncode != 0
    assert "permission denied" in denied_jobs.stderr
    denied_responses = _psql("set role anon; select count(*) from public.notary_pay_responses;", DB)
    assert denied_responses.returncode != 0
    assert "permission denied" in denied_responses.stderr
    denied_auth = _psql(
        "set session authorization notary_tester; set role authenticated; select count(*) from public.notary_pay_responses;",
        DB,
    )
    assert denied_auth.returncode != 0
    saved = _query(
        """
        set role anon;
        select public.submit_company_response(
          'Acme Signing, LLC', 'ops@example.com', 'Please look at the August jobs.'
        );
        """
    )
    assert len(saved.splitlines()[-1]) >= 32
    stored = _query(
        "select status || '|' || company_key from public.notary_pay_responses;"
    )
    assert stored == "pending_review|acme signing"
    refused = _psql(
        """
        set session authorization notary_tester;
        set role authenticated;
        select set_config('request.jwt.claim.sub', '%s', false);
        insert into public.notary_pay_jobs
          (company_name, company_key, job_date, fee_cents, attested)
        values ('Nope LLC', 'nope', current_date, 100, false);
        """
        % USER_A,
        DB,
    )
    assert refused.returncode != 0
    assert "attestation is required" in refused.stderr
