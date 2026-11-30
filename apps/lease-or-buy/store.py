"""Row builders for lease_comparisons and unlocks. No network calls."""

from __future__ import annotations

from engine import LeaseResult, plan_to_dict

PRODUCT = "lease_or_buy"


def scenario_row(user_id: str, name: str, result: LeaseResult, now_iso: str) -> dict:
    plan = result.plan
    assert plan is not None and result.lease is not None and result.buy is not None
    label = (name or "").strip() or "My lease or buy check"
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": plan_to_dict(plan),
        "summary": {
            "lower": result.lower,
            "gap": str(result.gap),
            "lease_payment": str(result.lease.payment),
            "buy_payment": str(result.buy.scheduled_payment),
            "state": plan.state,
            "selling_price": str(plan.selling_price),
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
