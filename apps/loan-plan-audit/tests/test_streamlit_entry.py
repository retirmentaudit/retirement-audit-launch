"""Import the entry file the way Streamlit Cloud runs it.

Streamlit execs the main file as __main__ with the repo as the working
directory. Another app in this repo also has a module named checkout.
"""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "apps" / "loan-plan-audit" / "app.py"


def _run(file_value: str) -> subprocess.CompletedProcess[str]:
    code = textwrap.dedent(
        """
        import os
        import sys
        from pathlib import Path

        repo = Path(os.environ["REPO"])
        dealer = repo / "apps" / "dealer-fee-audit"
        script = repo / "apps" / "loan-plan-audit" / "app.py"
        # Repo root first, then the dealer app ahead of this file, matching a
        # Cloud process whose path does not yet point at apps/loan-plan-audit.
        sys.path.insert(0, str(repo))
        sys.path.insert(0, str(dealer))
        src = script.read_text(encoding="utf-8").split("st.set_page_config", 1)[0]
        namespace = {"__name__": "__main__", "__file__": os.environ["ENTRY_FILE"]}
        exec(compile(src, str(script), "exec"), namespace)
        import checkout
        resolved = Path(checkout.__file__).resolve()
        expected = (repo / "apps" / "loan-plan-audit" / "checkout.py").resolve()
        if resolved != expected:
            raise SystemExit(f"loaded {resolved}")
        url = namespace["resolve_checkout_base"]("https://your-streamlit-app-url.streamlit.app")
        if url != "https://loanplanaudit.streamlit.app":
            raise SystemExit(url)
        print("ok")
        """
    )
    env = os.environ.copy()
    env["REPO"] = str(REPO)
    env["ENTRY_FILE"] = file_value
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_streamlit_exec_imports_this_apps_checkout_not_the_dealer_module():
    result = _run(str(SCRIPT))
    assert result.returncode == 0, result.stderr + result.stdout


def test_streamlit_exec_finds_checkout_when_file_is_only_the_basename():
    """Cloud has reported __file__ as app.py while the process cwd is the repo."""
    result = _run("app.py")
    assert result.returncode == 0, result.stderr + result.stdout
