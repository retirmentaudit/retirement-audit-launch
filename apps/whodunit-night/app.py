"""Whodunit Night. Streamlit entrypoint: apps/whodunit-night/app.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _app_dir() -> Path:
    """Directory that holds this app's checkout.py.

    Streamlit Cloud runs the entry file with the repo as the working directory.
    A bare ``import checkout`` can then load a sibling app's checkout.py.
    """
    here = Path(__file__).resolve()
    candidates = (
        here.parent,
        Path.cwd() / "apps" / "whodunit-night",
        here.parent / "apps" / "whodunit-night",
    )
    for candidate in candidates:
        folder = candidate.resolve()
        if (folder / "checkout.py").is_file() and (folder / "interface.py").is_file():
            return folder
    return here.parent


def _install_imports() -> Path:
    app_dir = _app_dir()
    app_dir_str = str(app_dir)
    sys.path[:] = [entry for entry in sys.path if entry != app_dir_str]
    sys.path.insert(0, app_dir_str)
    checkout_path = app_dir / "checkout.py"
    loaded = sys.modules.get("checkout")
    loaded_file = getattr(loaded, "__file__", None) if loaded is not None else None
    if loaded_file and Path(loaded_file).resolve() == checkout_path:
        return app_dir
    spec = importlib.util.spec_from_file_location("checkout", checkout_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {checkout_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["checkout"] = module
    spec.loader.exec_module(module)
    return app_dir


_install_imports()

import streamlit as st

from demo import DEMO_UNLOCK_TOKEN, FakeSupabase, demo_active, read_secret, use_fake_supabase
from interface import Ctx, run

st.set_page_config(page_title="Whodunit Night", page_icon="🕯️", layout="wide")

# This app reads only its own Stripe secret. It does not read STRIPE_SECRET_KEY.
REQUIRED = ("SUPABASE_URL", "SUPABASE_KEY", "WHODUNIT_STRIPE_SECRET_KEY", "APP_URL")

try:
    _secrets = st.secrets
except Exception:
    _secrets = None

_missing = [key for key in REQUIRED if not read_secret(_secrets, key)]
if _missing:
    st.error("Missing required secrets in secrets.toml: " + ", ".join(_missing))
    st.stop()

APP_URL = str(read_secret(_secrets, "APP_URL")).rstrip("/")
WHODUNIT_STRIPE_SECRET_KEY = read_secret(_secrets, "WHODUNIT_STRIPE_SECRET_KEY")
SUPABASE_URL = read_secret(_secrets, "SUPABASE_URL")
PRICE_ID = read_secret(_secrets, "WHODUNIT_STRIPE_PRICE_ID")
OPENAI_API_KEY = read_secret(_secrets, "OPENAI_API_KEY")
UNLOCK_RECORD_TOKEN = read_secret(_secrets, "WHODUNIT_UNLOCK_RECORD_TOKEN")
LOCAL_DEMO = demo_active(WHODUNIT_STRIPE_SECRET_KEY)

if LOCAL_DEMO and use_fake_supabase(SUPABASE_URL):
    if "_demo_db" not in st.session_state:
        st.session_state["_demo_db"] = {}
    supabase = FakeSupabase(st.session_state["_demo_db"])
else:
    from supabase import create_client

    supabase = create_client(SUPABASE_URL, read_secret(_secrets, "SUPABASE_KEY"))

import stripe

stripe.api_key = WHODUNIT_STRIPE_SECRET_KEY
LOCAL_SANDBOX = LOCAL_DEMO and isinstance(supabase, FakeSupabase)
if LOCAL_SANDBOX and not UNLOCK_RECORD_TOKEN:
    UNLOCK_RECORD_TOKEN = DEMO_UNLOCK_TOKEN

openai_client = None
if OPENAI_API_KEY:
    try:
        from openai import OpenAI

        openai_client = OpenAI(api_key=OPENAI_API_KEY)
    except Exception:
        openai_client = None

run(
    Ctx(
        supabase=supabase,
        stripe=stripe,
        price_id=PRICE_ID or None,
        app_url=APP_URL,
        local_sandbox=LOCAL_SANDBOX,
        unlock_token=UNLOCK_RECORD_TOKEN or None,
        openai_client=openai_client,
    )
)
