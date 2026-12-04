"""Company-name matching, pooled figures, and a notary's own totals.

Public figures are aggregates only. They never include a notary's name, a fee,
a single job, or an exact date. The same gates are enforced again in SQL.

The stored company key keeps legal suffixes, so "Acme LLC" and "Acme Inc."
stay separate. Suffix stripping is only for search suggestions.
"""

from __future__ import annotations

import calendar
import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from thresholds import (
    DAY_BUCKET,
    MAX_LARGEST_NOTARY_SHARE,
    MIN_DISTINCT_NOTARIES,
    MIN_PAID_JOBS,
    MIN_POOLED_JOBS,
    NAME_MAX_LENGTH,
    PCT_BUCKET,
    DAILY_SIGNUP_CAP,
    MIN_ACCOUNT_AGE_DAYS,
    MIN_JOBS_BEFORE_POOL,
    POOL_WINDOW_MONTHS,
)

DISPOSABLE_EMAIL_DOMAINS = frozenset({
    "10minutemail.com",
    "10minutemail.net",
    "burnermail.io",
    "discard.email",
    "discardmail.com",
    "dispostable.com",
    "emailondeck.com",
    "fakeinbox.com",
    "fakemail.net",
    "getairmail.com",
    "getnada.com",
    "grr.la",
    "guerrillamail.biz",
    "guerrillamail.com",
    "guerrillamail.de",
    "guerrillamail.info",
    "guerrillamail.net",
    "guerrillamail.org",
    "guerrillamailblock.com",
    "inboxkitten.com",
    "maildrop.cc",
    "mailcatch.com",
    "mailforspam.com",
    "mailinator.com",
    "mailinator.net",
    "mailnesia.com",
    "mailnull.com",
    "mintemail.com",
    "moakt.com",
    "mohmal.com",
    "mytemp.email",
    "sharklasers.com",
    "spam4.me",
    "spamgourmet.com",
    "temp-mail.io",
    "temp-mail.org",
    "tempinbox.com",
    "tempmail.com",
    "tempmail.net",
    "tempmailaddress.com",
    "tempmailo.com",
    "throwawaymail.com",
    "tmpmail.net",
    "tmpmail.org",
    "trash-mail.com",
    "trashmail.com",
    "trashmail.de",
    "trashmail.net",
    "yopmail.com",
    "yopmail.fr",
    "yopmail.net",
})

# Used only by search_name_key. Keep this list in sync with private.search_name_key.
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

BLOCKED_NAME_WORDS = (
    "scam",
    "scammer",
    "fraud",
    "fraudulent",
    "deadbeat",
    "thief",
    "thieves",
    "crook",
    "nonpayer",
    "swindle",
    "stiffed",
    "lawsuit",
    "criminal",
    "dishonest",
    "unethical",
    "beware",
    "worst",
    "cheat",
    "cheated",
    "stealing",
    "stole",
    "ripoff",
)
BLOCKED_NAME_PHRASES = (
    "dead beat",
    "never pays",
    "never paid",
    "never pay",
    "does not pay",
    "doesnt pay",
    "dont pay",
    "will not pay",
    "wont pay",
    "slow pay",
    "rip off",
)

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PLAIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &',.\-]*\Z")
_URL = re.compile(r"(https?://|www\.|\b[a-z0-9-]+\.(com|net|org|io|co|biz)\b)", re.I)

DUPLICATE_JOB_MESSAGE = "That job is already in your log."
PLAIN_NAME_MESSAGE = "Enter the company name only, without a web address, email, phone number, or a second sentence."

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
    "paid_sample_bucket",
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
    paid_sample_bucket: str | None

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


def months_ago(day: date, months: int) -> date:
    month_index = day.year * 12 + day.month - 1 - months
    year, month0 = divmod(month_index, 12)
    month = month0 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def normalize_company_key(name: str | None) -> str:
    """Lowercase key. Punctuation is folded. Legal suffixes stay in the key."""
    text = (name or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def search_name_key(name: str | None) -> str:
    """Suffix-stripped form used only to suggest a similar name. Not stored."""
    tokens = normalize_company_key(name).split()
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


def _folded_name(name: str) -> str:
    text = name.lower().replace("'", "").replace("’", "")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def company_name_error(name: str | None) -> str | None:
    """None when the name is a short plain company name."""
    cleaned = " ".join((name or "").split())
    if len(cleaned) < 2 or normalize_company_key(cleaned) == "":
        return "Enter the company name."
    if len(cleaned) > NAME_MAX_LENGTH:
        return f"Use a company name of {NAME_MAX_LENGTH} characters or fewer."
    if _PLAIN_NAME.fullmatch(cleaned) is None:
        return PLAIN_NAME_MESSAGE
    if _URL.search(cleaned) or "@" in cleaned:
        return PLAIN_NAME_MESSAGE
    if sum(character.isdigit() for character in cleaned) >= 7:
        return PLAIN_NAME_MESSAGE
    if len(re.findall(r"\.\s+\S", cleaned)) > 1:
        return PLAIN_NAME_MESSAGE
    folded = _folded_name(cleaned)
    tokens = set(folded.split())
    if any(word in tokens for word in BLOCKED_NAME_WORDS):
        return PLAIN_NAME_MESSAGE
    if any(phrase in folded for phrase in BLOCKED_NAME_PHRASES):
        return PLAIN_NAME_MESSAGE
    return None


def round_to_step(value: Decimal, step: int) -> int:
    quotient = (value / Decimal(step)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(quotient * step)


def sample_bucket(count: int) -> str:
    if count < 25:
        return "10-24"
    if count < 50:
        return "25-49"
    if count < 100:
        return "50-99"
    return "100+"


def paid_count_bucket(count: int) -> str:
    if count < 5:
        return "3-4"
    if count < 10:
        return "5-9"
    return sample_bucket(count)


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
        paid_sample_bucket=None,
    )


def _in_window(row: dict, as_of: date) -> bool:
    job_day = _as_date(row.get("job_date"))
    return job_day is not None and job_day >= months_ago(as_of, POOL_WINDOW_MONTHS)


def email_domain(email: str | None) -> str:
    text = (email or "").strip().lower()
    if "@" not in text:
        return ""
    return text.rsplit("@", 1)[-1]


_ICLOUD_DOMAINS = {"icloud.com", "me.com", "mac.com"}
_PLUS_TAG_DOMAINS = _ICLOUD_DOMAINS | {
    "outlook.com",
    "hotmail.com",
    "live.com",
    "msn.com",
    "yahoo.com",
    "ymail.com",
    "rocketmail.com",
}


def normalize_account_email(email: str | None) -> str:
    """Fold inbox aliases so one mailbox cannot open two accounts.

    Gmail drops dots and +tags. Outlook, Hotmail, Live, MSN, iCloud, and Yahoo
    drop +tags only. me.com and mac.com are the same iCloud mailbox. Dots stay
    on every domain except Gmail. A Yahoo hyphen address is left as written.
    """
    text = (email or "").strip().lower()
    if "@" not in text:
        return text
    local, domain = text.rsplit("@", 1)
    if domain in {"gmail.com", "googlemail.com"}:
        local = local.split("+", 1)[0].replace(".", "")
        domain = "gmail.com"
    elif domain in _PLUS_TAG_DOMAINS:
        local = local.split("+", 1)[0]
        if domain in _ICLOUD_DOMAINS:
            domain = "icloud.com"
    return f"{local}@{domain}"


def signup_block_reason(email: str | None) -> str | None:
    text = (email or "").strip()
    if _EMAIL.fullmatch(text) is None:
        return "Enter an email address."
    if email_domain(normalize_account_email(text)) in DISPOSABLE_EMAIL_DOMAINS:
        return "Use a regular email address. Disposable addresses are not accepted."
    return None


def signup_daily_limit_message(existing_today: int) -> str | None:
    if existing_today >= DAILY_SIGNUP_CAP:
        return "New accounts are paused for today. Try again tomorrow."
    return None


def can_contribute(profile: dict, job_count: int, as_of: date) -> bool:
    """Opted-in, confirmed email, account at least 7 days old, and 3 or more jobs."""
    if not profile.get("pool_opt_in") or not profile.get("email_verified"):
        return False
    created = _as_date(profile.get("created_at"))
    if created is None or (as_of - created).days < MIN_ACCOUNT_AGE_DAYS:
        return False
    return job_count >= MIN_JOBS_BEFORE_POOL


def pooled_jobs(jobs: list[dict], profiles: list[dict], company_key: str, as_of: date) -> list[dict]:
    """Eligible opted-in jobs from the last 24 months. Opting out drops them immediately."""
    counts = Counter(row.get("user_id") for row in jobs)
    eligible = {
        row["user_id"]
        for row in profiles
        if can_contribute(row, counts[row["user_id"]], as_of)
    }
    return [
        row
        for row in jobs
        if row.get("company_key") == company_key
        and row.get("user_id") in eligible
        and _in_window(row, as_of)
    ]


def _largest_share_exceeds(counts: list[int], total: int) -> bool:
    if total <= 0:
        return False
    largest = max(counts) if counts else 0
    # Strictly above 25%. A notary with exactly 25% does not block the figure.
    return (Decimal(largest) / Decimal(total)) > Decimal(str(MAX_LARGEST_NOTARY_SHARE))


def score_company(jobs: list[dict], profiles: list[dict], company_key: str, as_of: date) -> PublicScore:
    key = company_key or ""
    rows = pooled_jobs(jobs, profiles, key, as_of)
    if len(rows) < MIN_POOLED_JOBS:
        return _withheld(key)
    by_user: dict[str, int] = Counter(row["user_id"] for row in rows)
    if len(by_user) < MIN_DISTINCT_NOTARIES or _largest_share_exceeds(list(by_user.values()), len(rows)):
        return _withheld(key)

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
    if len(paid_days) < MIN_PAID_JOBS:
        return _withheld(key)

    names = Counter(row["company_name"] for row in rows)
    display_name = sorted(names.items(), key=lambda item: (-item[1], item[0]))[0][0]
    total = Decimal(len(rows))
    return PublicScore(
        company_key=key,
        display_name=display_name,
        enough_data=True,
        avg_days_to_pay=round_to_step(Decimal(sum(paid_days)) / Decimal(len(paid_days)), DAY_BUCKET),
        paid_within_30_pct=round_to_step(Decimal(within_30 * 100) / total, PCT_BUCKET),
        paid_within_60_pct=round_to_step(Decimal(within_60 * 100) / total, PCT_BUCKET),
        paid_within_90_pct=round_to_step(Decimal(within_90 * 100) / total, PCT_BUCKET),
        unpaid_past_90_pct=round_to_step(Decimal(unpaid_past_90 * 100) / total, PCT_BUCKET),
        sample_bucket=sample_bucket(len(rows)),
        paid_sample_bucket=paid_count_bucket(len(paid_days)),
    )


def passing_companies(jobs: list[dict], profiles: list[dict], as_of: date) -> list[PublicScore]:
    keys = sorted({row.get("company_key") for row in jobs if row.get("company_key")})
    return [score for key in keys if (score := score_company(jobs, profiles, key, as_of)).enough_data]


def suggest_names(query: str, public_scores: list[PublicScore], own_jobs: list[dict]) -> list[str]:
    """Existing names a notary can pick. Suffixes are ignored only here."""
    full = normalize_company_key(query)
    loose = search_name_key(query)
    if len(loose) < 2 and len(full) < 2:
        return []
    found: list[str] = []
    seen: set[str] = set()

    def add(label: str, key: str):
        if not label or key in seen:
            return
        hay_full = key
        hay_loose = search_name_key(label) or search_name_key(key)
        if loose and loose not in hay_loose and loose not in hay_full and full not in hay_full:
            return
        seen.add(key)
        found.append(label)

    for score in public_scores:
        if score.enough_data and score.display_name:
            add(score.display_name, score.company_key)
    for row in own_jobs:
        add(str(row.get("company_name") or ""), str(row.get("company_key") or ""))
    return found[:8]


def _nearest_int(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def personal_company_score(jobs: list[dict], company_key: str, as_of: date, user_id: str) -> dict:
    """One notary's own jobs for one company. Other people's rows are ignored.

    Counts and percentages are exact for that notary. They are not the rounded
    pooled publication, and they are not withheld for a small sample.
    """
    key = company_key or ""
    rows = [
        row
        for row in jobs
        if row.get("user_id") == user_id and (row.get("company_key") or "") == key
    ]
    names = Counter(str(row.get("company_name") or "") for row in rows if row.get("company_name"))
    display = sorted(names.items(), key=lambda item: (-item[1], item[0]))[0][0] if names else None
    paid_days: list[int] = []
    within_30 = within_60 = within_90 = unpaid_past_90 = counted = 0
    for row in rows:
        job_day = _as_date(row.get("job_date"))
        if job_day is None:
            continue
        counted += 1
        paid_on = _as_date(row.get("paid_on"))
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

    def pct(part: int) -> int | None:
        if counted == 0:
            return None
        return _nearest_int(Decimal(part * 100) / Decimal(counted))

    average = None
    if paid_days:
        average = _nearest_int(Decimal(sum(paid_days)) / Decimal(len(paid_days)))
    return {
        "company_key": key,
        "display_name": display,
        "job_count": counted,
        "avg_days_to_pay": average,
        "paid_within_30_pct": pct(within_30),
        "paid_within_60_pct": pct(within_60),
        "paid_within_90_pct": pct(within_90),
        "unpaid_past_90_pct": pct(unpaid_past_90),
    }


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


def different_fee_same_day(jobs: list[dict], *, user_id: str, company_key: str, job_date: date, fee_cents: int, ignore_id: str | None = None) -> bool:
    """Same notary, company, and date, with another fee. A warning, not a block."""
    day = job_date.isoformat()
    for row in jobs:
        if ignore_id is not None and row.get("id") == ignore_id:
            continue
        if row.get("user_id") != user_id or row.get("company_key") != company_key:
            continue
        if str(row.get("job_date") or "")[:10] != day:
            continue
        if int(row.get("fee_cents") or 0) != int(fee_cents):
            return True
    return False


def duplicate_job(jobs: list[dict], *, user_id: str, company_key: str, job_date: date, fee_cents: int, ignore_id: str | None = None) -> bool:
    day = job_date.isoformat()
    for row in jobs:
        if ignore_id is not None and row.get("id") == ignore_id:
            continue
        if row.get("user_id") != user_id or row.get("company_key") != company_key:
            continue
        if str(row.get("job_date") or "")[:10] == day and int(row.get("fee_cents") or 0) == int(fee_cents):
            return True
    return False


def validate_job(*, company_name: str, job_date: date, fee_cents: int, paid_on: date | None, attested: bool, as_of: date) -> list[str]:
    errors = []
    name_error = company_name_error(company_name)
    if name_error:
        errors.append(name_error)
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
    cleaned = " ".join((company_name or "").split())
    row = {
        "user_id": user_id,
        "company_name": cleaned,
        "company_key": normalize_company_key(cleaned),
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


def new_profile(user_id: str, now_iso: str, terms_accepted_at: str, terms_version: str) -> dict:
    return {
        "user_id": user_id,
        "pool_opt_in": False,
        "pool_opt_in_updated_at": None,
        "terms_accepted_at": terms_accepted_at,
        "terms_version": terms_version,
        "email_verified": False,
        "created_at": now_iso,
        "updated_at": now_iso,
    }


def validate_response(*, company_name: str, contact_email: str, message: str) -> list[str]:
    errors = []
    name_error = company_name_error(company_name)
    if name_error:
        errors.append(name_error)
    if not _EMAIL.match((contact_email or "").strip()):
        errors.append("Enter a contact email.")
    text = (message or "").strip()
    if len(text) < 10:
        errors.append("Enter a message of at least 10 characters.")
    if len(text) > 2000:
        errors.append("Message is too long.")
    return errors


def response_row(*, company_name: str, contact_email: str, message: str, submitted_by: str | None, now_iso: str) -> dict:
    """Stored so we may review it. Status is never anything but pending_review here."""
    cleaned = " ".join(company_name.split())
    return {
        "company_name": cleaned,
        "company_key": normalize_company_key(cleaned),
        "contact_email": contact_email.strip(),
        "message": message.strip(),
        "status": "pending_review",
        "dispute_open": False,
        "closed_at": None,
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
    return set(asdict(_withheld("")))
