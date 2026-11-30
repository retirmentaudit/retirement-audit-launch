"""Row builders for payoff_plans and unlocks. No network calls."""

from __future__ import annotations

from engine import Comparison, plan_to_dict

PRODUCT = "debt_payoff_planner"


def plan_row(user_id: str, name: str, comparison: Comparison, now_iso: str) -> dict:
    plan = comparison.plan
    focus = comparison.focus_result()
    label = (name or "").strip() or "My payoff plan"
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": plan_to_dict(plan),
        "summary": {
            "focus": comparison.focus,
            "months": None if focus is None else focus.months,
            "interest": None if focus is None else str(focus.total_interest),
            "state": plan.state,
            "extra_payment": str(plan.extra_payment),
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
