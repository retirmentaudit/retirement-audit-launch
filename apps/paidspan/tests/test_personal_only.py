"""Launch v1: one notary cannot read another notary's jobs or a combined figure."""

import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from demo import DEMO_USER_ID, FakeSupabase, seed_store
from pooling import POOLING_ENABLED
from store import (
    PoolingDisabled,
    company_suggestions,
    list_my_jobs,
    my_company_score,
    public_score,
    set_pool_opt_in,
)

ROOT = Path(__file__).resolve().parents[3] / "supabase" / "migrations"
MIGRATION = ROOT / "20261205_paidspan_personal_only.sql"
FIRST = ROOT / "20261204_paidspan.sql"
GRANT_DB = "paidspan_grant_test"
TODAY = date.today()
OTHER = "demo-notary-b"


def test_pooling_stays_off_for_launch():
    assert POOLING_ENABLED is False


def test_pool_opt_in_cannot_be_written_while_pooling_is_off():
    supabase = FakeSupabase(seed_store(TODAY))
    with pytest.raises(PoolingDisabled):
        set_pool_opt_in(supabase, DEMO_USER_ID, True, "2026-12-04T00:00:00+00:00")
    row = next(row for row in supabase.store["paidspan_profiles"] if row["user_id"] == DEMO_USER_ID)
    assert row["pool_opt_in"] is False


def test_user_a_cannot_read_user_b_jobs_or_any_aggregate():
    supabase = FakeSupabase(seed_store(TODAY))
    mine = list_my_jobs(supabase, DEMO_USER_ID)
    assert mine
    assert all(row["user_id"] == DEMO_USER_ID for row in mine)
    assert all(row["user_id"] != OTHER for row in mine)

    theirs = list_my_jobs(supabase, OTHER)
    assert theirs
    assert all(row["user_id"] == OTHER for row in theirs)
    assert not any(row["id"] in {job["id"] for job in mine} for row in theirs)

    score = my_company_score(supabase, DEMO_USER_ID, "northstar closing desk", TODAY)
    assert score["job_count"] == 2
    assert score["avg_days_to_pay"] == 18
    assert score["paid_within_30_pct"] == 100
    assert score["unpaid_past_90_pct"] == 0
    their_fees = {row["fee_cents"] for row in theirs}
    assert 12500 not in their_fees
    assert score["job_count"] != len(theirs)

    other_score = my_company_score(supabase, OTHER, "northstar closing desk", TODAY)
    assert other_score["job_count"] == 2
    assert other_score["avg_days_to_pay"] == 25
    assert other_score["avg_days_to_pay"] != score["avg_days_to_pay"]

    with pytest.raises(PoolingDisabled):
        public_score(supabase, "northstar closing desk", local_sandbox=True, as_of=TODAY)

    suggestions = company_suggestions(
        supabase, "cedar", DEMO_USER_ID, local_sandbox=True, as_of=TODAY
    )
    assert suggestions == []
    own_names = company_suggestions(
        supabase, "north", DEMO_USER_ID, local_sandbox=True, as_of=TODAY
    )
    assert own_names == ["Northstar Closing Desk"]


def test_personal_only_migration_blocks_the_pooled_functions():
    text = MIGRATION.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    lowered = code.lower()
    assert "pooling_enabled boolean not null default false" in lowered
    assert "values (1, false)" in lowered
    assert "if not private.paidspan_pooling_enabled() then" in text
    assert "return query" in lowered
    assert "security definer" in lowered
    assert "set search_path = ''" in lowered
    for function in (
        "public.paidspan_score_pooled(text)",
        "public.paidspan_score_catalog_pooled()",
        "public.search_paidspan_companies_pooled(text)",
        "public.paidspan_score(text)",
        "public.paidspan_score_catalog()",
        "public.search_paidspan_companies(text)",
    ):
        assert f"revoke all on function {function} from public, anon, authenticated" in lowered
    assert "grant execute on function public.paidspan_score(text) to authenticated" not in lowered
    assert "revoke all on table public.paidspan_company_scores from public, anon, authenticated" in lowered
    assert "revoke all on function public.submit_paidspan_response(text, text, text) from public, anon, authenticated" in lowered
    assert "from public.paidspan_jobs" not in lowered


def test_rerunning_the_first_migration_revokes_personal_only_grants():
    """20261204 grants the functions, then revokes them when the launch flag is false."""
    first = FIRST.read_text(encoding="utf-8").lower()
    assert "grant execute on function public.paidspan_score(text) to authenticated, service_role" in first
    assert "grant execute on function public.submit_paidspan_response(text, text, text) to anon, authenticated, service_role" in first
    guard = first.split("personal-only re-run guard", 1)[1]
    assert "if to_regclass('private.paidspan_launch') is null then" in guard
    assert "revoke all on function public.submit_paidspan_response(text, text, text) from public, anon, authenticated" in guard
    assert "revoke all on function public.paidspan_score(text) from public, anon, authenticated" in guard
    assert "revoke all on function public.paidspan_score_catalog() from public, anon, authenticated" in guard
    assert "revoke all on function public.search_paidspan_companies(text) from public, anon, authenticated" in guard
    assert "revoke all on table public.paidspan_company_scores from public, anon, authenticated" in guard
    assert "new.pool_opt_in := false" in first


def _psql(sql: str, database: str = "postgres") -> subprocess.CompletedProcess:
    if shutil.which("sudo") is None or shutil.which("psql") is None:
        pytest.skip("psql is not available")
    return subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-d", database, "-v", "ON_ERROR_STOP=1", "-t", "-A"],
        input=sql,
        text=True,
        capture_output=True,
    )


def _apply(path: Path):
    result = subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-d", GRANT_DB, "-v", "ON_ERROR_STOP=1", "-f", str(path)],
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr


def test_both_migrations_keep_pooled_and_response_grants_revoked():
    """Apply 20261205, re-run 20261204, and confirm anon and authenticated stay revoked."""
    if _psql("select 1;").returncode != 0:
        pytest.skip("local Postgres is not available")
    setup = _psql(
        f"""
        do $$ begin
          if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon nologin; end if;
          if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated nologin; end if;
          if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role nologin bypassrls; end if;
        end $$;
        select pg_terminate_backend(pid) from pg_stat_activity
          where datname = '{GRANT_DB}' and pid <> pg_backend_pid();
        drop database if exists {GRANT_DB};
        create database {GRANT_DB};
        """
    )
    assert setup.returncode == 0, setup.stderr
    stub = _psql(
        """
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
        """,
        GRANT_DB,
    )
    assert stub.returncode == 0, stub.stderr
    try:
        _apply(FIRST)
        _apply(MIGRATION)
        _apply(FIRST)
        privileges = _psql(
            """
            select has_function_privilege('anon', 'public.submit_paidspan_response(text,text,text)', 'execute')
              || '|' || has_function_privilege('authenticated', 'public.submit_paidspan_response(text,text,text)', 'execute')
              || '|' || has_function_privilege('authenticated', 'public.paidspan_score(text)', 'execute')
              || '|' || has_function_privilege('authenticated', 'public.paidspan_score_catalog()', 'execute')
              || '|' || has_function_privilege('authenticated', 'public.search_paidspan_companies(text)', 'execute')
              || '|' || has_table_privilege('authenticated', 'public.paidspan_company_scores', 'select');
            """,
            GRANT_DB,
        )
        assert privileges.returncode == 0, privileges.stderr
        assert privileges.stdout.strip().splitlines()[-1] == "f|f|f|f|f|f"
    finally:
        _psql(f"drop database if exists {GRANT_DB};")
