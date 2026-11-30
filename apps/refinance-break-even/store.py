"""Row builders for refinance_scenarios and unlocks. No network calls."""

from __future__ import annotations

from engine import RefinanceResult, plan_to_dict

PRODUCT = "refinance_break_even"


def scenario_row(user_id: str, name: str, result: RefinanceResult, now_iso: str) -> dict:
    plan = result.plan
    assert plan is not None and result.horizon is not None
    label = (name or "").strip() or "My refinance check"
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": plan_to_dict(plan),
        "summary": {
            "payment_savings": str(result.payment_savings),
            "true_breakeven_month": result.true_breakeven_month,
            "horizon_ahead": str(result.horizon.ahead),
            "state": plan.state,
            "balance": str(plan.balance),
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
