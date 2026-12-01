"""Ink, cream, and burgundy. Light inputs so the form stays readable."""

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,560;9..144,680&family=Source+Sans+3:wght@400;600;700&display=swap');
html, body, [class*="css"] { font-family: "Source Sans 3", "Segoe UI", sans-serif; }
.stApp { background: #F6F0E6; color: #1A120F; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { background: #1A120F; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] p {
  color: #F6F0E6 !important;
  -webkit-text-fill-color: #F6F0E6 !important;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stWidgetLabel"] p,
label, .stRadio label, .stCheckbox label {
  color: #1A120F !important;
  -webkit-text-fill-color: #1A120F !important;
}
.hero {
  background: #7A1F2B;
  color: #F6F0E6;
  border-radius: 28px;
  padding: 36px 32px 28px;
  margin-bottom: 16px;
}
.hero h1, .hero p, .hero li { color: #F6F0E6 !important; -webkit-text-fill-color: #F6F0E6 !important; }
.hero h1 {
  font-family: Fraunces, Georgia, serif;
  font-size: 3.4rem;
  line-height: 0.95;
  font-weight: 680;
  margin: 0 0 10px 0;
}
.tagline { font-size: 1.35rem; margin: 0 0 8px 0; }
.alt-tag { color: #F0D7A6 !important; -webkit-text-fill-color: #F0D7A6 !important; font-weight: 700; }
.banner {
  display: inline-block;
  background: #1A120F;
  color: #F6F0E6 !important;
  -webkit-text-fill-color: #F6F0E6 !important;
  border-radius: 999px;
  padding: 4px 10px;
  font-size: 0.78rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin-bottom: 10px;
}
.scene {
  background: #1A120F;
  color: #F6F0E6;
  border-radius: 22px;
  padding: 22px 24px;
  margin: 8px 0 16px 0;
}
.scene p { color: #F6F0E6 !important; -webkit-text-fill-color: #F6F0E6 !important; font-size: 1.08rem; line-height: 1.45; }
.cast-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin: 8px 0 16px 0; }
.cast {
  background: #fff;
  border: 1px solid #E4D3C4;
  border-top: 7px solid #7A1F2B;
  border-radius: 16px;
  padding: 14px 16px 12px;
}
.who { color: #7A5A30 !important; -webkit-text-fill-color: #7A5A30 !important; font-size: 0.82rem; letter-spacing: 0.04em; text-transform: uppercase; margin: 0; }
.role {
  font-family: Fraunces, Georgia, serif;
  font-size: 1.45rem;
  line-height: 1.05;
  margin: 4px 0;
  color: #1A120F !important;
  -webkit-text-fill-color: #1A120F !important;
}
.cast p { margin: 0; color: #1A120F !important; -webkit-text-fill-color: #1A120F !important; }
.lock {
  background: #fff;
  border: 2px dashed #7A1F2B;
  border-radius: 18px;
  padding: 18px;
  margin: 12px 0;
}
.card {
  background: #fff;
  border: 1px solid #E4D3C4;
  border-radius: 16px;
  padding: 12px 14px;
  margin-bottom: 10px;
}
[data-testid="stMarkdownContainer"] p.quiet-line,
.quiet-line {
  color: #6d5c50 !important;
  -webkit-text-fill-color: #6d5c50 !important;
  font-size: 0.92rem;
}
.quiet-footer, .quiet-footer a {
  color: #6d5c50 !important;
  -webkit-text-fill-color: #6d5c50 !important;
  font-size: 0.78rem !important;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
input, textarea {
  background: #fff !important;
  color: #1A120F !important;
  -webkit-text-fill-color: #1A120F !important;
  caret-color: #1A120F !important;
}
[data-baseweb="select"] > div { background: #fff !important; color: #1A120F !important; }
div.stButton > button[kind="primary"],
div.stButton > button[data-testid="stBaseButton-primary"] {
  background: #7A1F2B !important;
  color: #fff !important;
  border: none !important;
  border-radius: 12px !important;
  font-weight: 700 !important;
}
div.stButton > button[kind="primary"] *,
div.stButton > button[data-testid="stBaseButton-primary"] * {
  color: #fff !important;
  -webkit-text-fill-color: #fff !important;
}
div.stLinkButton > a,
a[data-testid="stBaseLinkButton-primary"] {
  background: #7A1F2B !important;
  color: #fff !important;
  border-radius: 12px !important;
}
div.stLinkButton > a *,
a[data-testid="stBaseLinkButton-primary"] * {
  color: #fff !important;
  -webkit-text-fill-color: #fff !important;
}
[data-testid="stToolbarActions"] { display: none !important; }
</style>
"""
