"""Row builders for whodunit_kits and unlocks. No network calls."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from checkout import PRODUCT

RETENTION_DAYS = 30


def kit_row(user_id: str, name: str, party: dict, kit: dict, now_iso: str) -> dict:
    label = (name or "").strip() or "My kit"
    created = datetime.fromisoformat(now_iso)
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": party,
        "kit": kit,
        "created_at": created.isoformat(),
        "updated_at": created.isoformat(),
        "expires_at": (created + timedelta(days=RETENTION_DAYS)).isoformat(),
    }


def unlock_is_active(row: dict | None) -> bool:
    if not row:
        return False
    return row.get("product") == PRODUCT and bool(row.get("stripe_checkout_session_id") or row.get("paid_at"))


def is_expired(row: dict, now: datetime | None = None) -> bool:
    raw = row.get("expires_at") or ""
    if not raw:
        return False
    try:
        expires = datetime.fromisoformat(str(raw))
    except ValueError:
        return False
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return expires < current


def sort_newest_first(rows: list[dict]) -> list[dict]:
    return sorted(rows or [], key=lambda row: row.get("updated_at") or row.get("created_at") or "", reverse=True)
