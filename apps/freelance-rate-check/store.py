"""Row builders for freelance_rate_scenarios and unlocks. No network calls."""

from __future__ import annotations

from engine import RateResult, plan_to_dict

PRODUCT = "freelance_rate_check"


def scenario_row(user_id: str, name: str, result: RateResult, now_iso: str) -> dict:
    plan = result.plan
    assert plan is not None and result.solved is not None and result.wage is not None
    label = (name or "").strip() or "My rate check"
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": plan_to_dict(plan),
        "summary": {
            "rate": str(result.solved.rate),
            "salary": str(plan.salary),
            "spendable": str(result.wage.spendable),
            "state": plan.state,
            "hours_per_week": plan.hours_per_week,
            "weeks": plan.weeks,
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
