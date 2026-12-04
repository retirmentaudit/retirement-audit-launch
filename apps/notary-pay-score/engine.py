"""Company-name matching, pooled figures, and a notary's own totals.

Public figures are aggregates only. They never include a notary's name, a fee,
a single job, or an exact date. The same gates are enforced again in SQL.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from thresholds import (
    DAY_BUCKET,
    MAX_LARGEST_NOTARY_SHARE,
    MIN_DISTINCT_NOTARIES,
    MIN_POOLED_JOBS,
    PCT_BUCKET,
)

# Trailing tokens removed so "Acme, LLC" and "ACME Inc." share one key.
# Multi-word forms are what remains after punctuation is turned into spaces
# ("L.L.C." -> "l l c"). Keep this list in sync with private.normalize_company_key.
SUFFIX_TOKENS = (
    "incorporated",
    "corporation",
    "company",
    "limited",
    "inc",
    "llc",
    "corp",
    "co",
    "ltd",
    "pllc",
    "llp",
    "lp",
    "pc",
)
_MULTIWORD_SUFFIXES = (("l", "l", "c"), ("p", "c"))

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

PUBLIC_FIELDS = (
    "company_key",
    "display_name",
    "enough_data",
    "avg_days_to_pay",
    "paid_within_30_pct",
    "paid_within_60_pct",
    "paid_within_90_pct",
    "unpaid_past_90_pct",
    "sample_bucket",
)


@dataclass(frozen=True)
class PublicScore:
    company_key: str
    display_name: str | None
    enough_data: bool
    avg_days_to_pay: int | None
    paid_within_30_pct: int | None
    paid_within_60_pct: int | None
    paid_within_90_pct: int | None
    unpaid_past_90_pct: int | None
    sample_bucket: str | None

    def as_public_dict(self) -> dict:
        return {field: getattr(self, field) for field in PUBLIC_FIELDS}


def _as_date(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def normalize_company_key(name: str | None) -> str:
    """Lowercase key with punctuation and trailing legal suffixes removed."""
    text = (name or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [part for part in text.split() if part]
    if len(tokens) > 1 and tokens[0] == "the":
        tokens = tokens[1:]
    changed = True
    while changed and len(tokens) > 1:
        changed = False
        for suffix in _MULTIWORD_SUFFIXES:
            if len(tokens) > len(suffix) and tuple(tokens[-len(suffix):]) == suffix:
                tokens = tokens[: -len(suffix)]
                changed = True
                break
        if changed:
            continue
        if tokens[-1] in SUFFIX_TOKENS:
            tokens = tokens[:-1]
            changed = True
    return " ".join(tokens)


def round_to_step(value: Decimal, step: int) -> int:
    quotient = (value / Decimal(step)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(quotient * step)


def sample_bucket(count: int) -> str:
    if count < 10:
        return "5-9"
    if count < 25:
        return "10-24"
    if count < 50:
        return "25-49"
    if count < 100:
        return "50-99"
    return "100+"


def _withheld(company_key: str) -> PublicScore:
    return PublicScore(
        company_key=company_key,
        display_name=None,
        enough_data=False,
        avg_days_to_pay=None,
        paid_within_30_pct=None,
        paid_within_60_pct=None,
        paid_within_90_pct=None,
        unpaid_past_90_pct=None,
        sample_bucket=None,
    )


def pooled_jobs(jobs: list[dict], profiles: list[dict], company_key: str) -> list[dict]:
    """Jobs whose notary has opted in. Opting out drops them immediately."""
    opted_in = {row["user_id"] for row in profiles if row.get("pool_opt_in")}
    return [
        row
        for row in jobs
        if row.get("company_key") == company_key and row.get("user_id") in opted_in
    ]


def _largest_share_exceeds(counts: list[int], total: int) -> bool:
    if total <= 0:
        return False
    largest = max(counts) if counts else 0
    # Strictly above 50%. An even split (exactly half) still publishes.
    return (Decimal(largest) / Decimal(total)) > Decimal(str(MAX_LARGEST_NOTARY_SHARE))


def score_company(jobs: list[dict], profiles: list[dict], company_key: str, as_of: date) -> PublicScore:
    key = company_key or ""
    rows = pooled_jobs(jobs, profiles, key)
    if len(rows) < MIN_POOLED_JOBS:
        return _withheld(key)
    by_user: dict[str, int] = Counter(row["user_id"] for row in rows)
    if len(by_user) < MIN_DISTINCT_NOTARIES or _largest_share_exceeds(list(by_user.values()), len(rows)):
        return _withheld(key)

    names = Counter(row["company_name"] for row in rows)
    display_name = sorted(names.items(), key=lambda item: (-item[1], item[0]))[0][0]
    paid_days: list[int] = []
    within_30 = within_60 = within_90 = unpaid_past_90 = 0
    for row in rows:
        job_day = _as_date(row.get("job_date"))
        paid_on = _as_date(row.get("paid_on"))
        if job_day is None:
            continue
        if paid_on is not None:
            days = (paid_on - job_day).days
            paid_days.append(days)
            if days <= 30:
                within_30 += 1
            if days <= 60:
                within_60 += 1
            if days <= 90:
                within_90 += 1
        elif (as_of - job_day).days > 90:
            unpaid_past_90 += 1

    total = Decimal(len(rows))
    average = None
    if paid_days:
        average = round_to_step(Decimal(sum(paid_days)) / Decimal(len(paid_days)), DAY_BUCKET)
    return PublicScore(
        company_key=key,
        display_name=display_name,
        enough_data=True,
        avg_days_to_pay=average,
        paid_within_30_pct=round_to_step(Decimal(within_30 * 100) / total, PCT_BUCKET),
        paid_within_60_pct=round_to_step(Decimal(within_60 * 100) / total, PCT_BUCKET),
        paid_within_90_pct=round_to_step(Decimal(within_90 * 100) / total, PCT_BUCKET),
        unpaid_past_90_pct=round_to_step(Decimal(unpaid_past_90 * 100) / total, PCT_BUCKET),
        sample_bucket=sample_bucket(len(rows)),
    )


def passing_companies(jobs: list[dict], profiles: list[dict], as_of: date) -> list[PublicScore]:
    keys = sorted({row.get("company_key") for row in jobs if row.get("company_key")})
    return [score for key in keys if (score := score_company(jobs, profiles, key, as_of)).enough_data]


def suggest_names(query: str, public_scores: list[PublicScore], own_jobs: list[dict]) -> list[str]:
    """Existing names a notary can pick.

    Public suggestions are companies that already clear the publication gates.
    A notary also sees names from their own log. A name only one other person
    has typed is not suggested.
    """
    needle = normalize_company_key(query)
    if len(needle) < 2 and len((query or "").strip()) < 2:
        return []
    found: list[str] = []
    seen: set[str] = set()

    def add(label: str, key: str):
        if not label or key in seen:
            return
        if needle and needle not in key and needle not in normalize_company_key(label):
            return
        if not needle and (query or "").strip().lower() not in label.lower():
            return
        seen.add(key)
        found.append(label)

    for score in public_scores:
        if score.enough_data and score.display_name:
            add(score.display_name, score.company_key)
    for row in own_jobs:
        add(str(row.get("company_name") or ""), str(row.get("company_key") or ""))
    return found[:8]


def personal_stats(jobs: list[dict]) -> dict:
    """Exact totals for the signed-in notary. These are not published."""
    outstanding = 0
    unpaid = 0
    grouped: dict[str, dict] = {}
    for row in jobs:
        fee = int(row.get("fee_cents") or 0)
        paid_on = _as_date(row.get("paid_on"))
        job_day = _as_date(row.get("job_date"))
        if paid_on is None:
            outstanding += fee
            unpaid += 1
        key = row.get("company_key") or ""
        bucket = grouped.setdefault(
            key,
            {
                "company_key": key,
                "company_name": row.get("company_name") or key,
                "jobs": 0,
                "paid": 0,
                "outstanding_cents": 0,
                "paid_days": [],
            },
        )
        bucket["jobs"] += 1
        if paid_on is None:
            bucket["outstanding_cents"] += fee
        else:
            bucket["paid"] += 1
            if job_day is not None:
                bucket["paid_days"].append((paid_on - job_day).days)
    companies = []
    for bucket in grouped.values():
        days = bucket.pop("paid_days")
        bucket["avg_days"] = round(sum(days) / len(days)) if days else None
        companies.append(bucket)
    companies.sort(key=lambda item: item["company_name"].lower())
    return {
        "outstanding_cents": outstanding,
        "job_count": len(jobs),
        "unpaid_count": unpaid,
        "companies": companies,
    }


def validate_job(*, company_name: str, job_date: date, fee_cents: int, paid_on: date | None, attested: bool, as_of: date) -> list[str]:
    errors = []
    key = normalize_company_key(company_name)
    if len((company_name or "").strip()) < 2 or len(key) < 2:
        errors.append("Enter the company name.")
    if len((company_name or "").strip()) > 120:
        errors.append("Company name is too long.")
    if job_date is None or job_date > as_of:
        errors.append("Job date cannot be in the future.")
    if fee_cents < 0 or fee_cents > 5_000_000:
        errors.append("Enter a fee from $0 to $50,000.")
    if paid_on is not None:
        if job_date is not None and paid_on < job_date:
            errors.append("Paid date cannot be before the job date.")
        if paid_on > as_of:
            errors.append("Paid date cannot be in the future.")
    if not attested:
        errors.append("Confirm that this entry is accurate and from your own signing job.")
    return errors


def job_row(*, user_id: str, company_name: str, job_date: date, fee_cents: int, paid_on: date | None, attested: bool, now_iso: str, job_id: str | None = None) -> dict:
    row = {
        "user_id": user_id,
        "company_name": " ".join((company_name or "").split()),
        "company_key": normalize_company_key(company_name),
        "job_date": job_date.isoformat(),
        "fee_cents": int(fee_cents),
        "paid_on": paid_on.isoformat() if paid_on else None,
        "attested": bool(attested),
        "updated_at": now_iso,
    }
    if job_id:
        row["id"] = job_id
    else:
        row["created_at"] = now_iso
    return row


def new_profile(user_id: str, now_iso: str) -> dict:
    return {
        "user_id": user_id,
        "pool_opt_in": False,
        "pool_opt_in_updated_at": None,
        "created_at": now_iso,
        "updated_at": now_iso,
    }


def validate_response(*, company_name: str, contact_email: str, message: str) -> list[str]:
    errors = []
    if len((company_name or "").strip()) < 2 or len(normalize_company_key(company_name)) < 2:
        errors.append("Enter the company name.")
    if len((company_name or "").strip()) > 120:
        errors.append("Company name is too long.")
    if not _EMAIL.match((contact_email or "").strip()):
        errors.append("Enter a contact email.")
    text = (message or "").strip()
    if len(text) < 10:
        errors.append("Enter a message of at least 10 characters.")
    if len(text) > 2000:
        errors.append("Message is too long.")
    return errors


def response_row(*, company_name: str, contact_email: str, message: str, submitted_by: str | None, now_iso: str) -> dict:
    """Stored for admin review. Status is never anything but pending_review here."""
    return {
        "company_name": " ".join(company_name.split()),
        "company_key": normalize_company_key(company_name),
        "contact_email": contact_email.strip(),
        "message": message.strip(),
        "status": "pending_review",
        "submitted_by": submitted_by,
        "created_at": now_iso,
    }


def dollars_to_cents(amount: float) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def public_dict_keys() -> tuple[str, ...]:
    return PUBLIC_FIELDS


def score_field_names() -> set[str]:
    return set(asdict(PublicScore("", None, False, None, None, None, None, None, None)))
