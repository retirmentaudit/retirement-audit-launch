"""Row builders for job_offer_comparisons and unlocks. No network calls."""

from __future__ import annotations

from engine import OfferResult, plan_to_dict

PRODUCT = "job_offer_check"


def scenario_row(user_id: str, name: str, result: OfferResult, now_iso: str) -> dict:
    plan = result.plan
    assert plan is not None and result.gap_total is not None and result.role_a and result.role_b
    label = (name or "").strip() or "My offer check"
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": plan_to_dict(plan),
        "summary": {
            "gap_total": str(result.gap_total),
            "gap_year_one": str(result.gap_year_one),
            "years": plan.years,
            "role_a": plan.role_a.nickname,
            "role_b": plan.role_b.nickname,
            "state": plan.state,
        },
        "created_at": now_iso,
        "updated_at": now_iso,
    }


def unlock_is_active(row: dict | None) -> bool:
    if not row:
        return False
    return row.get("product") == PRODUCT and bool(row.get("stripe_checkout_session_id") or row.get("paid_at"))


def sort_newest_first(rows: list[dict]) -> list[dict]:
    return sorted(rows or [], key=lambda row: row.get("updated_at") or row.get("created_at") or "", reverse=True)
