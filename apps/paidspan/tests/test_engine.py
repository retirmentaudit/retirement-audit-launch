"""Publication gates, name matching, opt-in, and a notary's own totals."""

from datetime import date, timedelta

from demo import NOTARY_B, NOTARY_C, NOTARY_D, DEMO_USER_ID, seed_store
from engine import (
    DUPLICATE_JOB_MESSAGE,
    PUBLIC_FIELDS,
    company_name_error,
    duplicate_job,
    format_money,
    job_row,
    new_profile,
    normalize_company_key,
    personal_stats,
    pooled_jobs,
    response_row,
    score_company,
    search_name_key,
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
    return store["paidspan_jobs"], store["paidspan_profiles"]


def test_seeded_northstar_publishes_rounded_figures_only():
    jobs, profiles = _seed()
    score = score_company(jobs, profiles, NORTH, AS_OF)
    assert score.enough_data is True
    assert score.display_name == "Northstar Closing Desk"
    assert score.avg_days_to_pay == 20
    assert score.avg_days_to_pay % DAY_BUCKET == 0
    assert score.paid_within_30_pct == 80
    assert score.paid_within_60_pct == 90
    assert score.paid_within_90_pct == 90
    assert score.unpaid_past_90_pct == 10
    assert score.paid_sample_bucket == "5-9"
    for value in (
        score.paid_within_30_pct,
        score.paid_within_60_pct,
        score.paid_within_90_pct,
        score.unpaid_past_90_pct,
    ):
        assert value % PCT_BUCKET == 0
    assert score.sample_bucket == "10-24"
    assert score.sample_bucket != "10"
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
    assert score.paid_sample_bucket is None
    assert score.display_name is None


def test_unknown_company_is_the_same_withheld_shape():
    score = score_company([], [], "no such company", AS_OF)
    assert score.enough_data is False
    assert score.sample_bucket is None
    assert score.avg_days_to_pay is None


def test_fewer_than_five_notaries_is_withheld_even_with_enough_jobs():
    jobs = []
    profiles = []
    for index, user in enumerate(("a", "b", "c", "d")):
        profiles.append({"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"})
        for n in range(3):
            jobs.append(_paid(user, "acme", index * 10 + n))
    assert len(jobs) >= MIN_POOLED_JOBS
    assert len({row["user_id"] for row in jobs}) < MIN_DISTINCT_NOTARIES
    score = score_company(jobs, profiles, "acme", AS_OF)
    assert score.enough_data is False


def test_more_than_25_percent_from_one_notary_is_withheld():
    users = ("a", "b", "c", "d", "e")
    profiles = [{"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"} for user in users]
    counts = {"a": 3, "b": 2, "c": 2, "d": 2, "e": 1}
    jobs = []
    offset = 0
    for user, count in counts.items():
        for _ in range(count):
            jobs.append(_paid(user, "acme", offset))
            offset += 1
    assert len(jobs) == MIN_POOLED_JOBS
    _ensure_mature(jobs, users)
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is False


def test_exactly_25_percent_still_publishes():
    users = ("a", "b", "c", "d", "e")
    profiles = [{"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"} for user in users]
    counts = {"a": 3, "b": 3, "c": 2, "d": 2, "e": 2}
    jobs = []
    offset = 0
    for user, count in counts.items():
        for _ in range(count):
            jobs.append(_paid(user, "acme", offset))
            offset += 1
    _ensure_mature(jobs, users)
    score = score_company(jobs, profiles, "acme", AS_OF)
    assert score.enough_data is True


def test_an_even_split_at_the_minimum_is_published():
    users = ("a", "b", "c", "d", "e")
    profiles = [{"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"} for user in users]
    jobs = []
    offset = 0
    for user in users:
        jobs.append(_paid(user, "acme", offset))
        jobs.append(_paid(user, "acme", offset + 1))
        offset += 2
    _ensure_mature(jobs, users)
    score = score_company(jobs, profiles, "acme", AS_OF)
    assert score.enough_data is True
    assert score.sample_bucket == "10-24"
    assert score.paid_sample_bucket == "10-24"


def test_fewer_than_three_paid_jobs_hides_the_figure():
    users = ("a", "b", "c", "d", "e")
    profiles = [{"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"} for user in users]
    jobs = []
    for index, user in enumerate(users):
        jobs.append(_paid(user, "acme", index))
        jobs.append(_unpaid(user, "acme", 100 + index))
    jobs[0]["paid_on"] = None
    jobs[2]["paid_on"] = None
    jobs[4]["paid_on"] = None
    paid = [row for row in jobs if row["paid_on"]]
    assert len(paid) == 2
    _ensure_mature(jobs, users)
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is False


def test_jobs_older_than_24_months_are_not_counted():
    users = ("a", "b", "c", "d", "e")
    profiles = [{"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"} for user in users]
    jobs = []
    offset = 0
    for user in users:
        jobs.append(_paid(user, "acme", offset))
        jobs.append(_paid(user, "acme", offset + 1))
        offset += 2
    _ensure_mature(jobs, users)
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is True
    for row in jobs:
        row["job_date"] = (AS_OF - timedelta(days=800)).isoformat()
        row["paid_on"] = (AS_OF - timedelta(days=790)).isoformat()
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is False


def test_opt_out_removes_that_notary_from_the_pool():
    jobs, profiles = _seed()
    before = pooled_jobs(jobs, profiles, NORTH, AS_OF)
    assert len(before) == 10
    for row in profiles:
        if row["user_id"] == NOTARY_D:
            row["pool_opt_in"] = False
    after = pooled_jobs(jobs, profiles, NORTH, AS_OF)
    assert NOTARY_D not in {row["user_id"] for row in after}
    assert score_company(jobs, profiles, NORTH, AS_OF).enough_data is False


def test_opt_in_defaults_off_and_the_demo_notary_is_excluded():
    jobs, profiles = _seed()
    created = new_profile("new-user", "2026-12-03T00:00:00+00:00", "2026-12-03T00:00:00+00:00", "2026-12-draft")
    assert created["pool_opt_in"] is False
    assert created["terms_version"] == "2026-12-draft"
    demo = next(row for row in profiles if row["user_id"] == DEMO_USER_ID)
    assert demo["pool_opt_in"] is False
    pooled_users = {row["user_id"] for row in pooled_jobs(jobs, profiles, NORTH, AS_OF)}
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


def test_legal_suffixes_stay_in_the_key_and_are_stripped_only_for_search():
    assert normalize_company_key("Acme Signing, LLC") == "acme signing llc"
    assert normalize_company_key("ACME SIGNING, INC.") == "acme signing inc"
    assert normalize_company_key("Acme Signing, LLC") != normalize_company_key("ACME SIGNING, INC.")
    assert search_name_key("Acme Signing, LLC") == "acme signing"
    assert search_name_key("ACME SIGNING, INC.") == "acme signing"
    assert normalize_company_key("  The Harbor Desk, Inc.  ") == "the harbor desk inc"
    assert search_name_key("The Harbor Desk, Inc.") == "harbor desk"
    assert normalize_company_key("Northstar Closing Desk") == "northstar closing desk"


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
    assert row["company_key"] == "acme signing llc"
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
    assert row["company_key"] == "northstar closing desk llc"
    assert row["dispute_open"] is False
    assert row["closed_at"] is None
    assert set(row) == {
        "company_name",
        "company_key",
        "contact_email",
        "message",
        "status",
        "dispute_open",
        "closed_at",
        "submitted_by",
        "created_at",
    }


def test_unverified_or_new_accounts_are_left_out_of_the_pool():
    users = ("a", "b", "c", "d", "e")
    jobs = []
    offset = 0
    for user in users:
        for _ in range(3):
            jobs.append(_paid(user, "acme", offset))
            offset += 1
    profiles = [
        {"user_id": user, "pool_opt_in": True, "email_verified": True, "created_at": "2020-01-01"}
        for user in users
    ]
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is True
    profiles[0]["email_verified"] = False
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is False
    profiles[0]["email_verified"] = True
    profiles[0]["created_at"] = (AS_OF - timedelta(days=3)).isoformat()
    assert score_company(jobs, profiles, "acme", AS_OF).enough_data is False


def test_name_suggestions_use_a_full_public_score():
    from engine import PublicScore

    score = PublicScore("acme signing", "Acme Signing", True, 20, 80, 90, 90, 10, "10-24", "5-9")
    assert suggest_names("acme", [score], []) == ["Acme Signing"]


def test_attempt_hmac_uses_the_pepper_and_not_plain_sha256(monkeypatch):
    import hashlib
    import hmac

    from store import attempt_hmac

    monkeypatch.delenv("PAIDSPAN_HASH_PEPPER", raising=False)
    digest = attempt_hmac("203.0.113.8", local_sandbox=True)
    plain = hashlib.sha256(b"203.0.113.8").hexdigest()
    expected = hmac.new(b"local-demo-pepper-not-for-production", b"203.0.113.8", hashlib.sha256).hexdigest()
    assert digest == expected
    assert digest != plain


def test_gmail_addresses_collapse_to_one_inbox():
    from engine import normalize_account_email

    assert normalize_account_email("A.B+tag@gmail.com") == "ab@gmail.com"
    assert normalize_account_email("ab@googlemail.com") == "ab@gmail.com"
    assert normalize_account_email("A.B@example.com") == "a.b@example.com"
    assert normalize_account_email("First.Last+tag@outlook.com") == "first.last@outlook.com"
    assert normalize_account_email("firstlast@outlook.com") == "firstlast@outlook.com"
    assert normalize_account_email("Name+tag@hotmail.com") == "name@hotmail.com"
    assert normalize_account_email("Name+tag@me.com") == "name@icloud.com"
    assert normalize_account_email("Name+tag@yahoo.com") == "name@yahoo.com"
    assert normalize_account_email("name-extra@yahoo.com") == "name-extra@yahoo.com"


def test_a_different_fee_on_the_same_day_is_a_warning_not_a_block():
    from engine import different_fee_same_day

    existing = [_paid("user-1", "acme", 1)]
    existing[0]["fee_cents"] = 10000
    day = date.fromisoformat(existing[0]["job_date"])
    assert different_fee_same_day(
        existing, user_id="user-1", company_key="acme", job_date=day, fee_cents=15000
    )
    assert not duplicate_job(
        existing, user_id="user-1", company_key="acme", job_date=day, fee_cents=15000
    )


def test_disposable_email_is_blocked_and_the_daily_cap_is_enforced():
    from engine import signup_block_reason, signup_daily_limit_message
    from thresholds import DAILY_SIGNUP_CAP

    assert signup_block_reason("notary@example.com") is None
    assert signup_block_reason("a@mailinator.com") is not None
    assert signup_block_reason("a@YOPMAIL.com") is not None
    assert signup_daily_limit_message(DAILY_SIGNUP_CAP - 1) is None
    assert signup_daily_limit_message(DAILY_SIGNUP_CAP) is not None


def test_company_names_block_accusations_urls_phones_and_extra_sentences():
    assert company_name_error("Acme Signing LLC") is None
    for bad in (
        "Acme scam LLC",
        "Never Pays Closings",
        "Acme https://example.com",
        "ops@example.com",
        "Call 555-123-4567",
        "Acme. They never paid. Really.",
        "A" * 61,
    ):
        assert company_name_error(bad) is not None, bad


def test_duplicate_jobs_are_rejected():
    existing = [_paid("user-1", "acme", 1)]
    existing[0]["id"] = "row-1"
    existing[0]["fee_cents"] = 12500
    day = date.fromisoformat(existing[0]["job_date"])
    assert duplicate_job(existing, user_id="user-1", company_key="acme", job_date=day, fee_cents=12500)
    assert not duplicate_job(
        existing, user_id="user-1", company_key="acme", job_date=day, fee_cents=12500, ignore_id="row-1"
    )
    assert not duplicate_job(existing, user_id="user-2", company_key="acme", job_date=day, fee_cents=12500)
    assert DUPLICATE_JOB_MESSAGE.startswith("That job")


def _ensure_mature(jobs, users):
    for user in users:
        owned = sum(1 for row in jobs if row.get("user_id") == user)
        for n in range(3 - owned):
            extra = _paid(user, "other co", 800 + len(jobs) + n)
            extra["company_key"] = "other co"
            extra["fee_cents"] = 40 + n
            jobs.append(extra)


def _unpaid(user: str, company: str, offset: int) -> dict:
    row = _paid(user, company, offset)
    row["paid_on"] = None
    row["job_date"] = (AS_OF - timedelta(days=120)).isoformat()
    return row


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
