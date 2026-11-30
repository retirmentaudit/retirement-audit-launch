"""Row builders for housing_comparisons and unlocks. No network calls."""

from __future__ import annotations

from engine import HousingResult, housing_to_dict

PRODUCT = "rent_or_buy"


def comparison_row(user_id: str, name: str, result: HousingResult, now_iso: str) -> dict:
    plan = result.plan
    label = (name or "").strip() or "My comparison"
    return {
        "user_id": user_id,
        "name": label[:120],
        "inputs": housing_to_dict(plan),
        "summary": {
            "horizon_years": plan.horizon_years,
            "wealth_gap": str(result.wealth_gap),
            "break_even_year": result.break_even_year,
            "state": plan.state,
            "home_price": str(plan.home_price),
            "monthly_rent": str(plan.monthly_rent),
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
