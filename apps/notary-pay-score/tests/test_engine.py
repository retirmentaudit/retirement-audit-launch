"""Publication gates, name matching, opt-in, and a notary's own totals."""

from datetime import date, timedelta

from demo import NOTARY_B, NOTARY_C, NOTARY_D, DEMO_USER_ID, seed_store
from engine import (
    PUBLIC_FIELDS,
    format_money,
    job_row,
    new_profile,
    normalize_company_key,
    personal_stats,
    pooled_jobs,
    response_row,
    score_company,
    suggest_names,
    validate_job,
    validate_response,
)
from thresholds import DAY_BUCKET, MIN_DISTINCT_NOTARIES, MIN_POOLED_JOBS, PCT_BUCKET

AS_OF = date(2026, 12, 3)
NORTH = "northstar closing desk"
BIRCH = "birch lane signings"


def _seed():
    store = seed_store(AS_OF)
    return store["notary_pay_jobs"], store["notary_pay_profiles"]


def test_seeded_northstar_publishes_rounded_figures_only():
    jobs, profiles = _seed()
    score = score_company(jobs, profiles, NORTH, AS_OF)
    assert score.enough_data is True
    assert score.display_name == "Northstar Closing Desk"
    assert score.avg_days_to_pay == 20
    assert score.avg_days_to_pay % DAY_BUCKET == 0
    assert score.paid_within_30_pct == 65
    assert score.paid_within_60_pct == 85
    assert score.paid_within_90_pct == 85
    assert score.unpaid_past_90_pct == 15
    for value in (
        score.paid_within_30_pct,
        score.paid_within_60_pct,
        score.paid_within_90_pct,
        score.unpaid_past_90_pct,
    ):
        assert value % PCT_BUCKET == 0
    assert score.sample_bucket == "5-9"
    assert score.sample_bucket != "6"
    public = score.as_public_dict()
    assert set(public) == set(PUBLIC_FIELDS)
    blob = " ".join(str(value) for value in public.values())
    assert DEMO_USER_ID not in blob
    assert NOTARY_B not in blob
    assert "fee" not in public
    assert "job_date" not in public
    assert "paid_on" not in public
    assert "user_id" not in public


def test_below_threshold_hides_every_number():
    jobs, profiles = _seed()
    score = score_company(jobs, profiles, BIRCH, AS_OF)
    assert score.enough_data is False
    assert score.avg_days_to_pay is None
    assert score.paid_within_30_pct is None
    assert score.paid_within_60_pct is None
    assert score.paid_within_90_pct is None
    assert score.unpaid_past_90_pct is None
    assert score.sample_bucket is None
    assert score.display_name is None


def test_unknown_company_is_the_same_withheld_shape():
    score = score_company([], [], "no such company", AS_OF)
    assert score.enough_data is False
    assert score.sample_bucket is None
    assert score.avg_days_to_pay is None


def test_fewer_than_three_notaries_is_withheld_even_with_enough_jobs():
    jobs = []
    profiles = []
    for index, user in enumerate(("a", "b")):
        profiles.append({"user_id": user, "pool_opt_in": True})
        for n in range(4):
            jobs.append(_paid(user, "acme", index * 10 + n))
    assert len(jobs) >= MIN_POOLED_JOBS
    score = score_company(jobs, profiles, "acme", AS_OF)
    assert score.enough_data is False


def test_one_notary_with_more_than_half_the_jobs_is_withheld():
    profiles = [{"user_id": user, "pool_opt_in": True} for user in ("a", "b", "c")]
    jobs = [_paid("a", "acme", n) for n in range(3)]
    jobs.append(_paid("b", "acme", 10))
    jobs.append(_paid("c", "acme", 11))
    assert len(jobs) == MIN_POOLED_JOBS
    assert len({row["user_id"] for row in jobs}) == MIN_DISTINCT_NOTARIES
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is False


def test_an_even_split_at_the_minimum_is_published():
    profiles = [{"user_id": user, "pool_opt_in": True} for user in ("a", "b", "c")]
    jobs = [_paid("a", "acme", 1), _paid("a", "acme", 2), _paid("b", "acme", 3), _paid("b", "acme", 4), _paid("c", "acme", 5)]
    score = score_company(jobs, profiles, "acme", AS_OF)
    assert score.enough_data is True
    assert score.sample_bucket == "5-9"


def test_opt_out_removes_that_notary_from_the_pool():
    jobs, profiles = _seed()
    before = pooled_jobs(jobs, profiles, NORTH)
    assert len(before) == 6
    for row in profiles:
        if row["user_id"] == NOTARY_D:
            row["pool_opt_in"] = False
    after = pooled_jobs(jobs, profiles, NORTH)
    assert NOTARY_D not in {row["user_id"] for row in after}
    assert score_company(jobs, profiles, NORTH, AS_OF).enough_data is False


def test_opt_in_defaults_off_and_the_demo_notary_is_excluded():
    jobs, profiles = _seed()
    created = new_profile("new-user", "2026-12-03T00:00:00+00:00")
    assert created["pool_opt_in"] is False
    demo = next(row for row in profiles if row["user_id"] == DEMO_USER_ID)
    assert demo["pool_opt_in"] is False
    pooled_users = {row["user_id"] for row in pooled_jobs(jobs, profiles, NORTH)}
    assert DEMO_USER_ID not in pooled_users
    assert {NOTARY_B, NOTARY_C, NOTARY_D} <= pooled_users


def test_personal_stats_are_exact_and_private():
    jobs, _profiles = _seed()
    mine = [row for row in jobs if row["user_id"] == DEMO_USER_ID]
    stats = personal_stats(mine)
    assert stats["outstanding_cents"] == 17500 + 9500
    assert format_money(stats["outstanding_cents"]) == "$270.00"
    assert stats["job_count"] == 5
    assert stats["unpaid_count"] == 2
    by_name = {row["company_name"]: row for row in stats["companies"]}
    assert by_name["Northstar Closing Desk"]["avg_days"] == 18
    assert by_name["Harbor Desk Signings"]["avg_days"] == 61
    assert by_name["Pine Route Closings"]["avg_days"] is None


def test_name_variants_share_one_key():
    pairs = (
        ("Acme Signing, LLC", "acme signing"),
        ("ACME SIGNING, INC.", "acme signing"),
        ("Acme Signing", "acme signing"),
        ("Acme Signing L.L.C.", "acme signing"),
        ("Acme & Sons Company", "acme and sons"),
        ("  The Harbor Desk, Inc.  ", "harbor desk"),
        ("Pine Route Closings", "pine route closings"),
        ("Acme-Signing, Inc.", "acme signing"),
        ("Acme, LLC, Inc.", "acme"),
        ("Northstar Closing Desk", "northstar closing desk"),
    )
    for raw, expected in pairs:
        assert normalize_company_key(raw) == expected


def test_suggestions_use_published_names_and_the_notarys_own_log():
    jobs, profiles = _seed()
    from engine import passing_companies

    public = passing_companies(jobs, profiles, AS_OF)
    assert [score.company_key for score in public] == [NORTH]
    own = [row for row in jobs if row["user_id"] == DEMO_USER_ID]
    assert suggest_names("northstar", public, own) == ["Northstar Closing Desk"]
    assert suggest_names("birch", public, own) == ["Birch Lane Signings"]
    assert suggest_names("zzzz", public, own) == []


def test_a_job_requires_an_attestation_and_has_no_comment_field():
    errors = validate_job(
        company_name="Acme Signing LLC",
        job_date=AS_OF - timedelta(days=3),
        fee_cents=12500,
        paid_on=AS_OF,
        attested=False,
        as_of=AS_OF,
    )
    assert any("accurate" in error for error in errors)
    row = job_row(
        user_id="user-1",
        company_name="Acme Signing, LLC",
        job_date=AS_OF - timedelta(days=3),
        fee_cents=12500,
        paid_on=AS_OF,
        attested=True,
        now_iso="2026-12-03T00:00:00+00:00",
    )
    assert row["company_key"] == "acme signing"
    assert row["attested"] is True
    assert "comment" not in row
    assert "review" not in row
    assert "rating" not in row
    assert "notes" not in row


def test_company_response_is_stored_as_pending_and_not_a_published_note():
    errors = validate_response(company_name="A", contact_email="not-an-email", message="short")
    assert errors
    row = response_row(
        company_name="Northstar Closing Desk, LLC",
        contact_email="ops@example.com",
        message="Please review the jobs dated in August.",
        submitted_by=None,
        now_iso="2026-12-03T00:00:00+00:00",
    )
    assert row["status"] == "pending_review"
    assert row["company_key"] == NORTH
    assert set(row) == {
        "company_name",
        "company_key",
        "contact_email",
        "message",
        "status",
        "submitted_by",
        "created_at",
    }


def _paid(user: str, company: str, offset: int) -> dict:
    job_day = AS_OF - timedelta(days=30 + offset)
    return {
        "user_id": user,
        "company_name": company,
        "company_key": company,
        "job_date": job_day.isoformat(),
        "paid_on": (job_day + timedelta(days=10)).isoformat(),
        "fee_cents": 10000,
    }
