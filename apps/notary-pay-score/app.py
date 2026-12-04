"""Notary Payment Tracker. Streamlit entrypoint: apps/notary-pay-score/app.py."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from demo import FakeSupabase, demo_active, read_secret, use_fake_supabase
from interface import Ctx, run

st.set_page_config(page_title="Notary Payment Tracker (working name)", page_icon="📒", layout="wide")

REQUIRED = ("SUPABASE_URL", "SUPABASE_KEY", "APP_URL")

try:
    _secrets = st.secrets
except Exception:
    _secrets = None

_missing = [key for key in REQUIRED if not read_secret(_secrets, key)]
if _missing:
    st.error("Missing required secrets in secrets.toml: " + ", ".join(_missing))
    st.stop()

APP_URL = str(read_secret(_secrets, "APP_URL")).rstrip("/")
SUPABASE_URL = read_secret(_secrets, "SUPABASE_URL")
STRIPE_SECRET_KEY = read_secret(_secrets, "STRIPE_SECRET_KEY")
PRICE_ID = read_secret(_secrets, "STRIPE_PRICE_ID_NOTARYPAY")
LOCAL_DEMO = demo_active(STRIPE_SECRET_KEY)

if LOCAL_DEMO and use_fake_supabase(SUPABASE_URL):
    if "_demo_db" not in st.session_state:
        st.session_state["_demo_db"] = FakeSupabase().store
    supabase = FakeSupabase(st.session_state["_demo_db"])
else:
    from supabase import create_client

    supabase = create_client(SUPABASE_URL, read_secret(_secrets, "SUPABASE_KEY"))

LOCAL_SANDBOX = LOCAL_DEMO and isinstance(supabase, FakeSupabase)

run(
    Ctx(
        supabase=supabase,
        app_url=APP_URL,
        local_sandbox=LOCAL_SANDBOX,
        price_id=PRICE_ID or None,
    )
)
