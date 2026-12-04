"""Local-only stubs so the app can run without Stripe or Supabase.

Turn it on with NOTARY_PAY_SCORE_LOCAL_DEMO=1. It refuses to run when the
Stripe secret is a live key. Do not set the variable on Streamlit Cloud.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

DEMO_USER_ID = "demo-local-user"
DEMO_EMAIL = "demo@example.com"
NOTARY_B = "demo-notary-b"
NOTARY_C = "demo-notary-c"
NOTARY_D = "demo-notary-d"
NOTARY_E = "demo-notary-e"
NOTARY_F = "demo-notary-f"

_PLACEHOLDERS = {
    "SUPABASE_URL": "https://example.supabase.co",
    "SUPABASE_KEY": "local-demo-not-a-key",
    "STRIPE_SECRET_KEY": "sk_test_local_demo_not_a_key",
    "STRIPE_PRICE_ID_NOTARYPAY": "price_local_demo_notarypay",
    "APP_URL": "http://localhost:8501",
}


def demo_requested() -> bool:
    return os.environ.get("NOTARY_PAY_SCORE_LOCAL_DEMO") == "1"


def read_secret(secrets, name: str):
    try:
        if secrets is not None and name in secrets and secrets[name]:
            return secrets[name]
    except Exception:
        pass
    if demo_requested():
        return _PLACEHOLDERS.get(name)
    return None


def demo_active(stripe_secret_key: str | None) -> bool:
    if not demo_requested():
        return False
    return not str(stripe_secret_key or "").startswith("sk_live")


def use_fake_supabase(url: str | None) -> bool:
    host = str(url or "")
    return "example.supabase.co" in host or host.startswith("http://127.0.0.1")


def query_param(query_params, name: str):
    if query_params is None:
        return None
    try:
        value = query_params.get(name)
    except Exception:
        return None
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _ago(today: date, days: int) -> str:
    return (today - timedelta(days=days)).isoformat()


def _job(user_id: str, company_name: str, company_key: str, job_date: str, fee_cents: int, paid_on: str | None, row_id: str) -> dict:
    return {
        "id": row_id,
        "user_id": user_id,
        "company_name": company_name,
        "company_key": company_key,
        "job_date": job_date,
        "fee_cents": fee_cents,
        "paid_on": paid_on,
        "attested": True,
        "created_at": job_date + "T00:00:00+00:00",
        "updated_at": job_date + "T00:00:00+00:00",
    }


def _profile(user_id: str, opted_in: bool) -> dict:
    return {
        "user_id": user_id,
        "pool_opt_in": opted_in,
        "pool_opt_in_updated_at": None,
        "terms_accepted_at": "2026-01-01T00:00:00+00:00",
        "terms_version": "2026-12-draft",
        "email_verified": True,
        "email": f"{user_id}@example.com",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    }


def seed_store(today: date | None = None) -> dict:
    """Fictional companies and notaries. The signed-in demo notary is opted out.

    Northstar clears the publication gates without the demo notary:
    10 jobs, 5 notaries, 2 jobs each (20%, which is not more than 25%), 9 paid.
    Birch Lane stays under the gates.
    """
    today = today or date.today()
    north = "northstar closing desk"
    birch = "birch lane signings"
    harbor = "harbor desk signings"
    pine = "pine route closings"
    jobs = [
        _job(NOTARY_B, "Northstar Closing Desk", north, _ago(today, 40), 11000, _ago(today, 20), "seed-n1"),
        _job(NOTARY_B, "Northstar Closing Desk", north, _ago(today, 50), 12000, _ago(today, 20), "seed-n2"),
        _job(NOTARY_C, "Northstar Closing Desk", north, _ago(today, 30), 10000, _ago(today, 20), "seed-n3"),
        _job(NOTARY_C, "Northstar Closing Desk", north, _ago(today, 60), 10500, _ago(today, 20), "seed-n4"),
        _job(NOTARY_D, "Northstar Closing Desk", north, _ago(today, 25), 13000, _ago(today, 10), "seed-n5"),
        _job(NOTARY_D, "Northstar Closing Desk", north, _ago(today, 45), 13500, _ago(today, 20), "seed-n6"),
        _job(NOTARY_E, "Northstar Closing Desk", north, _ago(today, 20), 14000, _ago(today, 5), "seed-n7"),
        _job(NOTARY_E, "Northstar Closing Desk", north, _ago(today, 200), 9000, None, "seed-n8"),
        _job(NOTARY_F, "Northstar Closing Desk", north, _ago(today, 18), 15000, _ago(today, 8), "seed-n9"),
        _job(NOTARY_F, "Northstar Closing Desk", north, _ago(today, 28), 15500, _ago(today, 13), "seed-n10"),
        _job(NOTARY_D, "Cedar Route Signings", "cedar route signings", _ago(today, 12), 6000, _ago(today, 6), "seed-c1"),
        _job(NOTARY_E, "Cedar Route Signings", "cedar route signings", _ago(today, 11), 6100, _ago(today, 5), "seed-c2"),
        _job(NOTARY_F, "Cedar Route Signings", "cedar route signings", _ago(today, 9), 6200, _ago(today, 4), "seed-c3"),
        _job(NOTARY_B, "Birch Lane Signings", birch, _ago(today, 10), 8000, _ago(today, 5), "seed-b1"),
        _job(NOTARY_C, "Birch Lane Signings", birch, _ago(today, 15), 8500, None, "seed-b2"),
        _job(DEMO_USER_ID, "Northstar Closing Desk", north, _ago(today, 40), 12500, _ago(today, 21), "seed-me1"),
        _job(DEMO_USER_ID, "Northstar Closing Desk", north, _ago(today, 70), 15000, _ago(today, 53), "seed-me2"),
        _job(DEMO_USER_ID, "Birch Lane Signings", birch, _ago(today, 20), 17500, None, "seed-me3"),
        _job(DEMO_USER_ID, "Harbor Desk Signings", harbor, _ago(today, 90), 20000, _ago(today, 29), "seed-me4"),
        _job(DEMO_USER_ID, "Pine Route Closings", pine, _ago(today, 120), 9500, None, "seed-me5"),
    ]
    profiles = [
        _profile(DEMO_USER_ID, False),
        _profile(NOTARY_B, True),
        _profile(NOTARY_C, True),
        _profile(NOTARY_D, True),
        _profile(NOTARY_E, True),
        _profile(NOTARY_F, True),
    ]
    return {
        "notary_pay_jobs": jobs,
        "notary_pay_profiles": profiles,
        "notary_pay_responses": [],
    }


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, store: dict, table: str):
        self.store = store
        self.table = table
        self.payload = None
        self.filters = []
        self.op = "select"

    def select(self, *_args, **_kwargs):
        self.op = "select"
        return self

    def insert(self, payload):
        self.op = "insert"
        self.payload = dict(payload)
        return self

    def update(self, payload):
        self.op = "update"
        self.payload = dict(payload)
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def delete(self):
        self.op = "delete"
        return self

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        if self.op == "insert":
            row = dict(self.payload or {})
            row.setdefault("id", f"row-{len(rows) + 1}")
            rows.append(row)
            return _Result([row])
        matched = [row for row in rows if all(row.get(key) == value for key, value in self.filters)]
        if self.op == "update":
            for row in matched:
                row.update(self.payload or {})
            return _Result([dict(row) for row in matched])
        if self.op == "delete":
            self.store[self.table] = [row for row in rows if row not in matched]
            return _Result([dict(row) for row in matched])
        return _Result([dict(row) for row in matched])


class FakeSupabase:
    """In-memory stand-in. It never opens a network connection."""

    def __init__(self, store=None, today: date | None = None):
        self.store = store if store is not None else seed_store(today)
        self.auth = self._Auth()

    def table(self, name: str):
        return _Query(self.store, name)

    class _Auth:
        def get_user(self):
            return None

        def sign_out(self):
            return None

        def set_session(self, _access, _refresh):
            return None

        def sign_in_with_password(self, _credentials):
            raise RuntimeError("Local demo does not contact Supabase.")

        def sign_up(self, _credentials):
            raise RuntimeError("Local demo does not contact Supabase.")
