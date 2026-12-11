"""Paper canvas, navy type, and dark-on-light inputs (including iOS Safari)."""

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Space+Grotesk:wght@500;700&display=swap');
html, body, [class*="css"] {
  font-family: Inter, "Segoe UI", sans-serif;
}
.stApp {
  background: #F7F5F0;
  color: #0B1F3A;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] {
  background: #0B1F3A;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {
  color: #F7F5F0 !important;
  -webkit-text-fill-color: #F7F5F0 !important;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stWidgetLabel"] p,
[data-testid="stCaptionContainer"] p,
label, .stRadio label, .stCheckbox label {
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
}
h1.quick-title {
  font-family: "Space Grotesk", Inter, sans-serif;
  font-size: 1.7rem;
  line-height: 1.15;
  margin: 0.2rem 0 0.4rem 0;
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
}
.stNumberInput input {
  min-height: 48px;
  font-size: 1.05rem;
}
.hero {
  background: #0B1F3A;
  color: #F7F5F0;
  border-radius: 28px;
  padding: 36px 32px;
  margin-bottom: 18px;
}
.hero h1, .hero p, .hero li { color: #F7F5F0 !important; -webkit-text-fill-color: #F7F5F0 !important; }
.hero h1 {
  font-family: "Space Grotesk", Inter, sans-serif;
  font-size: 2.4rem;
  line-height: 1.05;
  margin: 0 0 8px 0;
}
.tagline { font-size: 1.05rem; line-height: 1.35; margin: 0 0 8px 0; }
ul.landing-points {
  margin: 0.1rem 0 0.35rem 0;
  padding-left: 1.15rem;
}
ul.landing-points li {
  margin: 0.28rem 0;
  line-height: 1.35;
}
.free-note {
  font-weight: 600;
  line-height: 1.35;
  margin: 0.15rem 0 0.7rem 0;
}
@media (max-width: 640px) {
  .hero { padding: 22px 18px; border-radius: 18px; }
  .hero h1 { font-size: 1.85rem; }
  h1.quick-title { font-size: 1.5rem; }
  .tagline { font-size: 1.02rem; }
  .block-container { padding-left: 1rem; padding-right: 1rem; }
  [data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]:has(button[kind="primary"]),
  [data-testid="stMainBlockContainer"] [data-testid="stButton"]:has(button[kind="primary"]) {
    width: 100% !important;
  }
  [data-testid="stMainBlockContainer"] button[kind="primary"] {
    width: 100% !important;
    min-height: 48px;
  }
}
[data-testid="stMarkdownContainer"] a.pay-link {
  display: block;
  background: #0B1F3A !important;
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
  text-align: center;
  text-decoration: none !important;
  font-weight: 700;
  border-radius: 12px;
  padding: 0.7rem 1rem;
  margin: 0.4rem 0 0.6rem 0;
  cursor: pointer;
  pointer-events: auto;
}
table.preview { width: 100%; border-collapse: collapse; margin: 4px 0 8px 0; }
table.preview th, table.preview td {
  text-align: left;
  padding: 10px 4px;
  border-bottom: 1px solid #E4DFD4;
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
}
table.preview td:last-child, table.preview th:last-child { text-align: right; font-variant-numeric: tabular-nums; }
.tagline { margin: 0 0 8px 0; }
.alt-tag { color: #2BD9A0 !important; -webkit-text-fill-color: #2BD9A0 !important; font-weight: 600; }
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
.rules {
  background: transparent;
  border: none;
  padding: 0;
  margin: 0 0 8px 0;
  color: #6b7280 !important;
  -webkit-text-fill-color: #6b7280 !important;
  font-size: 0.8rem;
}
.card {
  background: #ffffff;
  border: 1px solid #E4DFD4;
  border-radius: 18px;
  padding: 16px 18px;
  margin-bottom: 12px;
}
.big {
  font-family: "Space Grotesk", Inter, sans-serif;
  font-size: 2.2rem;
  font-weight: 700;
  color: #0B1F3A;
  margin: 0;
}
.mint { color: #14956C !important; -webkit-text-fill-color: #14956C !important; }
.coral { color: #C2412F !important; -webkit-text-fill-color: #C2412F !important; }
.chip {
  display: inline-block;
  margin: 0 8px 8px 0;
  padding: 6px 10px;
  border-radius: 999px;
  background: #ffffff;
  border: 1px solid #D9D3C7;
  font-size: 0.88rem;
}
.blur-target {
  filter: blur(7px);
  user-select: none;
  pointer-events: none;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
[data-testid="stChatInput"] textarea,
textarea,
input[type="text"],
input[type="password"],
input[type="email"],
input[type="number"] {
  background-color: #ffffff !important;
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
  caret-color: #0B1F3A !important;
  color-scheme: light;
}
input::placeholder, textarea::placeholder {
  color: #64748b !important;
  -webkit-text-fill-color: #64748b !important;
  opacity: 1 !important;
}
input:-webkit-autofill, textarea:-webkit-autofill {
  -webkit-text-fill-color: #0B1F3A !important;
  caret-color: #0B1F3A !important;
}
[data-baseweb="select"] > div {
  background-color: #ffffff !important;
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
}
[data-baseweb="select"] span,
[data-baseweb="select"] div {
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
}
div.stButton > button[kind="primary"],
div.stButton > button[data-testid="stBaseButton-primary"] {
  background: #0B1F3A !important;
  color: #ffffff !important;
  border: none !important;
  border-radius: 12px !important;
  font-weight: 700 !important;
}
div.stButton > button[kind="primary"] *,
div.stButton > button[data-testid="stBaseButton-primary"] *,
div.stDownloadButton > button[kind="primary"],
div.stDownloadButton > button[kind="primary"] *,
div.stDownloadButton > button[data-testid="stBaseButton-primary"],
div.stDownloadButton > button[data-testid="stBaseButton-primary"] * {
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
}
div.stDownloadButton > button[kind="primary"],
div.stDownloadButton > button[data-testid="stBaseButton-primary"] {
  background: #0B1F3A !important;
  border: none !important;
  border-radius: 12px !important;
}
div.stButton > button[kind="secondary"],
div.stButton > button[data-testid="stBaseButton-secondary"] {
  background: #ffffff !important;
  color: #0B1F3A !important;
  border: 1px solid #0B1F3A !important;
  border-radius: 12px !important;
}
div.stButton > button[kind="secondary"] *,
div.stButton > button[data-testid="stBaseButton-secondary"] * {
  color: #0B1F3A !important;
  -webkit-text-fill-color: #0B1F3A !important;
}
[data-testid="stDownloadButton"] [data-testid="stBaseButton-primary"],
[data-testid="stDownloadButton"] [data-testid="stBaseButton-primary"] [data-testid="stMarkdownContainer"] p {
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
}
div[data-testid="stAlert"] * { color: #0B1F3A !important; -webkit-text-fill-color: #0B1F3A !important; }
div[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {
  background: #fff1f0 !important;
  border: 1px solid #FF6B5A !important;
}
div[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {
  background: #eef7ff !important;
}
div[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {
  background: #E7FBF4 !important;
}
[data-testid="stToolbarActions"] { display: none !important; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] label p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] p {
  color: #F7F5F0 !important;
  -webkit-text-fill-color: #F7F5F0 !important;
}
div.stLinkButton > a,
div.stLinkButton > a *,
a[data-testid="stBaseLinkButton-primary"],
a[data-testid="stBaseLinkButton-primary"] *,
a[data-testid="stBaseLinkButton-primary"]:hover,
a[data-testid="stBaseLinkButton-primary"]:hover * {
  background-color: #0B1F3A !important;
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
}
</style>
"""
