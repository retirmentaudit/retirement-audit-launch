"""Launch v1: one notary cannot read another notary's jobs or a combined figure."""

from datetime import date
from pathlib import Path

import pytest

from demo import DEMO_USER_ID, FakeSupabase, seed_store
from pooling import POOLING_ENABLED
from store import PoolingDisabled, company_suggestions, list_my_jobs, my_company_score, public_score

MIGRATION = Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "20261205_paidspan_personal_only.sql"
TODAY = date.today()
OTHER = "demo-notary-b"


def test_pooling_stays_off_for_launch():
    assert POOLING_ENABLED is False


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
    assert "from public.paidspan_jobs" not in lowered
