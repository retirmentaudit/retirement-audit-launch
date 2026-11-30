"""Names stay consistent across the app and the portfolio index."""

from pathlib import Path

from copy_text import HEADLINE

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[1]


def test_page_title_and_downloads_use_the_product_name():
    assert HEADLINE == "Freelance Rate Check"
    app_source = (APP / "app.py").read_text(encoding="utf-8")
    interface = (APP / "interface.py").read_text(encoding="utf-8")
    assert 'page_title="Freelance Rate Check"' in app_source
    assert 'file_name="freelance-rate-check.pdf"' in interface
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Freelance Rate Check" in readme
    assert "STRIPE_PRICE_ID_FREELANCE" in readme
    assert "Not deployed" in readme
