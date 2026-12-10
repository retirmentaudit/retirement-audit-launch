"""Paper canvas, navy type, and dark-on-light inputs (including iOS Safari)."""

THEME_CSS = """
<style>
html, body, [class*="css"] {
  font-family: "Segoe UI", "Helvetica Neue", sans-serif;
}
.stApp {
  background: #F6F5F2;
  color: #1C2430;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] {
  background: #1C2430;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {
  color: #F6F5F2 !important;
  -webkit-text-fill-color: #F6F5F2 !important;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stWidgetLabel"] p,
[data-testid="stCaptionContainer"] p,
label, .stRadio label, .stCheckbox label {
  color: #1C2430 !important;
  -webkit-text-fill-color: #1C2430 !important;
}
.hero {
  background: #1C2430;
  color: #F6F5F2;
  border-radius: 28px;
  padding: 36px 32px;
  margin-bottom: 18px;
}
.hero h1, .hero p, .hero li { color: #F6F5F2 !important; -webkit-text-fill-color: #F6F5F2 !important; }
.hero h1 {
  font-family: "Segoe UI", "Helvetica Neue", sans-serif;
  font-size: 3.1rem;
  line-height: 1.02;
  margin: 0 0 8px 0;
}
.tagline { font-size: 1.35rem; margin: 0 0 8px 0; }
.alt-tag { color: #FF7A1A !important; -webkit-text-fill-color: #FF7A1A !important; font-weight: 600; }
[data-testid="stMarkdownContainer"] p.quiet-line,
[data-testid="stMarkdownContainer"] .quiet-line {
  color: #6b7280 !important;
  -webkit-text-fill-color: #6b7280 !important;
  font-size: 0.9rem;
  font-weight: 400;
  margin: 2px 0 14px 0;
}
[data-testid="stMarkdownContainer"] p.quiet-footer,
[data-testid="stMarkdownContainer"] .quiet-footer,
[data-testid="stMarkdownContainer"] .quiet-footer a,
.fine-print, .strip, .disclaimer {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  padding: 2px 0 !important;
  margin: 4px 0 0 0;
  color: #6b7280 !important;
  -webkit-text-fill-color: #6b7280 !important;
  font-size: 0.78rem !important;
  line-height: 1.45;
  font-weight: 400;
}
.card {
  background: #ffffff;
  border: 1px solid #E4DFD4;
  border-radius: 18px;
  padding: 16px 18px;
  margin-bottom: 12px;
}
.big {
  font-family: "Segoe UI", "Helvetica Neue", sans-serif;
  font-size: 2.2rem;
  font-weight: 700;
  color: #1C2430;
  margin: 0;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
textarea,
input[type="text"],
input[type="password"],
input[type="email"],
input[type="number"] {
  background-color: #ffffff !important;
  color: #1C2430 !important;
  -webkit-text-fill-color: #1C2430 !important;
  caret-color: #1C2430 !important;
  color-scheme: light;
}
input::placeholder, textarea::placeholder {
  color: #64748b !important;
  -webkit-text-fill-color: #64748b !important;
  opacity: 1 !important;
}
[data-baseweb="select"] > div,
[data-baseweb="select"] span,
[data-baseweb="select"] div {
  background-color: #ffffff !important;
  color: #1C2430 !important;
  -webkit-text-fill-color: #1C2430 !important;
}
div.stButton > button[kind="primary"],
div.stButton > button[data-testid="stBaseButton-primary"] {
  background: #1C2430 !important;
  color: #ffffff !important;
  border: none !important;
  border-radius: 12px !important;
  font-weight: 700 !important;
}
div.stButton > button[kind="primary"] *,
div.stButton > button[data-testid="stBaseButton-primary"] * {
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
}
div.stButton > button[kind="secondary"],
div.stButton > button[data-testid="stBaseButton-secondary"] {
  background: #ffffff !important;
  color: #1C2430 !important;
  border: 1px solid #1C2430 !important;
  border-radius: 12px !important;
}
div.stButton > button:disabled,
div.stButton > button:disabled * {
  background: #E4DFD4 !important;
  color: #6b7280 !important;
  -webkit-text-fill-color: #6b7280 !important;
  border: none !important;
}
div[data-testid="stAlert"] * { color: #1C2430 !important; -webkit-text-fill-color: #1C2430 !important; }
[data-testid="stToolbarActions"] { display: none !important; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] label p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] p {
  color: #F6F5F2 !important;
  -webkit-text-fill-color: #F6F5F2 !important;
}
[data-testid="stSidebar"] div.stButton > button,
[data-testid="stSidebar"] div.stButton > button * {
  background: transparent !important;
  color: #F6F5F2 !important;
  -webkit-text-fill-color: #F6F5F2 !important;
  border: 1px solid #F6F5F2 !important;
}
</style>
"""
