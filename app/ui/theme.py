"""Premium styling: glassmorphism, gradients, animations. Injected into Streamlit."""

PALETTES = {
    "dark": {
        "bg": "#000000",
        "bg2": "#0B0B0F",
        "card": "rgba(20, 20, 26, 0.65)",
        "border": "rgba(255,255,255,0.10)",
        "text": "#F2F2F5",
        "muted": "#9AA0B5",
        "accent": "#3B82F6",
        "accent2": "#06B6D4",
        "good": "#22C55E",
        "warn": "#F59E0B",
        "crit": "#EF4444",
    },
    "light": {
        "bg": "#F4F5FB",
        "bg2": "#FFFFFF",
        "card": "rgba(255,255,255,0.85)",
        "border": "rgba(20,20,50,0.10)",
        "text": "#1A1A2E",
        "muted": "#5B6170",
        "accent": "#2563EB",
        "accent2": "#0891B2",
        "good": "#16A34A",
        "warn": "#D97706",
        "crit": "#DC2626",
    },
}


def css(theme: str = "light") -> str:
    # Dark mode removed — the app is always light/white.
    p = PALETTES["light"]
    return f"""
<style>
/* Fonts loaded non-blocking via effects.py (components.html injection) */

:root {{
  --bg: {p['bg']}; --bg2: {p['bg2']}; --card: {p['card']};
  --border: {p['border']}; --text: {p['text']}; --muted: {p['muted']};
  --accent: {p['accent']}; --accent2: {p['accent2']};
  --good: {p['good']}; --warn: {p['warn']}; --crit: {p['crit']};
}}

/* Clean solid light background (gradient mesh removed) */
body {{
  background: var(--bg) !important;
}}
@keyframes meshDrift {{
  0%   {{ background-position: 0% 0%, 0% 0%, 0% 0%, 0% 0%, 0 0; }}
  100% {{ background-position: 7% 5%, -6% 4%, 5% -5%, -5% -4%, 0 0; }}
}}
.stApp {{
  background: transparent;
  color: var(--text);
  font-family: 'Inter', sans-serif;
}}
[data-testid="stAppViewContainer"] {{ background: transparent; }}
.block-container {{ position: relative; z-index: 1; }}
/* Force ALL Streamlit text to follow the active theme (fixes white text in light mode) */
.stApp, .stApp p, .stApp span, .stApp label, .stApp li, .stApp div,
.stMarkdown, .stCaption, [data-testid="stMarkdownContainer"],
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] *,
.stRadio label, .stSelectbox label, .stMultiSelect label,
section[data-testid="stSidebar"] * {{ color: var(--text); }}
.stApp .muted, .stCaption, [data-testid="stCaptionContainer"] {{ color: var(--muted) !important; }}
/* dataframe text */
[data-testid="stDataFrame"] * {{ color: var(--text); }}
h1,h2,h3,h4 {{ font-family: 'Sora', sans-serif; color: var(--text); letter-spacing:-0.5px; }}
.block-container {{ padding-top: 2rem; max-width: 1300px; }}

/* ---------- Animations ---------- */
@keyframes fadeUp {{ from {{opacity:0; transform:translateY(24px);}} to {{opacity:1; transform:translateY(0);}} }}
@keyframes scaleIn {{ from {{opacity:0; transform:scale(0.94);}} to {{opacity:1; transform:scale(1);}} }}
@keyframes float {{ 0%,100% {{transform:translateY(0);}} 50% {{transform:translateY(-18px);}} }}
@keyframes shimmer {{ 0% {{background-position:-400px 0;}} 100% {{background-position:400px 0;}} }}
@keyframes glowPulse {{ 0%,100% {{box-shadow:0 0 0 rgba(108,92,231,0);}} 50% {{box-shadow:0 0 28px rgba(108,92,231,0.45);}} }}

.fade-up {{ animation: fadeUp 0.6s cubic-bezier(.2,.8,.2,1) both; }}
.fade-up.d1 {{ animation-delay:.05s; }} .fade-up.d2 {{ animation-delay:.12s; }}
.fade-up.d3 {{ animation-delay:.19s; }} .fade-up.d4 {{ animation-delay:.26s; }}
.fade-up.d5 {{ animation-delay:.33s; }} .fade-up.d6 {{ animation-delay:.40s; }}

/* ---------- Glass cards ---------- */
.glass {{
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 18px;
  padding: 22px 24px;
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  box-shadow: 0 8px 30px rgba(0,0,0,0.18);
  transition: transform .35s cubic-bezier(.2,.8,.2,1), box-shadow .35s, border-color .35s;
  animation: scaleIn .5s both;
}}
.glass:hover {{
  transform: translateY(-6px);
  border-color: rgba(108,92,231,0.5);
  box-shadow: 0 18px 50px rgba(108,92,231,0.28);
}}
/* equal-height cards inside a Streamlit column row */
div[data-testid="stHorizontalBlock"] div[data-testid="column"] {{ display:flex; }}
div[data-testid="stHorizontalBlock"] div[data-testid="column"] > div {{ width:100%; }}
.feature-card {{ min-height: 170px; display:flex; flex-direction:column; }}
.feature-card .fc-icon {{ font-size:2.2rem; }}
.feature-card h3 {{ margin:12px 0 6px; font-size:1.15rem; }}
.feature-card p {{ color:var(--muted); margin:0; line-height:1.5; }}

/* ---------- Insight cards (roomy) ---------- */
.insight-card {{ padding: 26px 30px; margin-bottom: 16px; }}
.insight-card h4 {{ margin:0 0 6px; font-size:1.1rem; }}
.insight-card ul {{ margin:0; }}
.insight-card li {{ color:var(--text); }}

/* ---------- KPI cards ---------- */
.kpi {{ display:flex; flex-direction:column; gap:6px; min-height:120px; justify-content:center; }}
.kpi .label {{ font-size:.78rem; color:var(--muted); text-transform:uppercase; letter-spacing:1px; }}
.kpi .value {{ font-family:'Sora'; font-size:2.1rem; font-weight:800;
  background:linear-gradient(120deg,var(--accent),var(--accent2));
  -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}
.kpi .trend {{ font-size:.8rem; color:var(--muted); }}

/* ---------- Hero ---------- */
.hero {{
  position:relative; text-align:center; padding:80px 20px 60px;
  border-radius:26px; overflow:hidden;
  background:
    radial-gradient(600px 300px at 50% -20%, rgba(0,210,255,0.20), transparent 70%),
    linear-gradient(135deg, rgba(108,92,231,0.28), rgba(0,210,255,0.10));
  border:1px solid var(--border);
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.08), 0 20px 60px rgba(0,0,0,0.25);
}}
.hero h1 {{ font-size:4rem; margin:0; font-weight:800; letter-spacing:-2px;
  background:linear-gradient(120deg,#ffffff 10%, var(--accent2) 50%, var(--accent) 90%);
  background-size:200% auto;
  -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  background-clip:text;
  animation: shimmerText 6s linear infinite;
  text-shadow: 0 0 40px rgba(108,92,231,0.3);
}}
@keyframes shimmerText {{ to {{ background-position:200% center; }} }}
.hero .badge {{ display:inline-block; margin-bottom:18px; padding:6px 16px;
  border-radius:999px; font-size:.78rem; letter-spacing:1.5px; text-transform:uppercase;
  color:var(--accent2); border:1px solid rgba(0,210,255,0.35);
  background:rgba(0,210,255,0.08); }}
.hero p {{ color:var(--muted); font-size:1.25rem; margin-top:14px; font-weight:400; }}
.hero .author {{ margin-top:8px; font-size:.95rem; letter-spacing:2px;
  text-transform:uppercase; color:var(--accent2); font-weight:600; }}
.hero .logo {{ font-size:3.6rem; animation:float 5s ease-in-out infinite; }}
.orb {{ position:absolute; border-radius:50%; filter:blur(50px); opacity:.45; animation:float 7s ease-in-out infinite; }}
.orb.a {{ width:180px; height:180px; background:var(--accent); top:-50px; left:6%; }}
.orb.b {{ width:140px; height:140px; background:var(--accent2); bottom:-40px; right:10%; animation-delay:1.5s; }}
.orb.c {{ width:90px; height:90px; background:#A855F7; top:30%; right:20%; animation-delay:.8s; }}

/* ---------- Pills / severity ---------- */
.pill {{ display:inline-block; padding:3px 12px; border-radius:999px; font-size:.74rem; font-weight:600; }}
.pill.good {{ background:rgba(34,197,94,.15); color:var(--good); }}
.pill.warn {{ background:rgba(245,158,11,.15); color:var(--warn); }}
.pill.crit {{ background:rgba(239,68,68,.15); color:var(--crit); }}

/* ---------- Progress ---------- */
.bar {{ height:8px; border-radius:999px; background:rgba(255,255,255,.08); overflow:hidden; }}
.bar > span {{ display:block; height:100%; border-radius:999px;
  background:linear-gradient(90deg,var(--accent),var(--accent2)); transition:width 1s ease; }}

/* ---------- Stage tracker ---------- */
.stage {{ display:flex; align-items:center; gap:10px; padding:8px 0; animation:fadeUp .4s both; }}
.stage .dot {{ width:22px; height:22px; border-radius:50%; display:grid; place-items:center;
  background:var(--good); color:#fff; font-size:.8rem; }}

/* ---------- Buttons ---------- */
.stButton > button {{
  background:linear-gradient(120deg,var(--accent),var(--accent2));
  color:#fff; border:none; border-radius:12px; padding:.6rem 1.4rem;
  font-weight:600; transition:transform .2s, box-shadow .3s;
}}
.stButton > button:hover {{ transform:translateY(-2px); box-shadow:0 10px 26px rgba(108,92,231,.4); }}

/* sidebar */
section[data-testid="stSidebar"] {{ background:var(--bg2); border-right:1px solid var(--border); }}

/* ---------- Inputs follow the app theme (selectbox / multiselect / inputs) ---------- */
div[data-baseweb="select"] > div,
div[data-baseweb="input"],
div[data-baseweb="base-input"] {{
  background-color: var(--bg2) !important;
  border-color: var(--border) !important;
  color: var(--text) !important;
}}
div[data-baseweb="select"] *,
div[data-baseweb="input"] *,
.stSelectbox div[role="button"],
.stMultiSelect div[role="button"] {{ color: var(--text) !important; }}
/* dropdown arrow / clear icons */
div[data-baseweb="select"] svg {{ fill: var(--muted) !important; }}
/* open dropdown menu */
div[data-baseweb="popover"] ul[role="listbox"],
div[data-baseweb="menu"] {{ background-color: var(--bg2) !important; border:1px solid var(--border) !important; }}
li[role="option"] {{ background-color: var(--bg2) !important; color: var(--text) !important; }}
li[role="option"]:hover {{ background-color: var(--card) !important; }}
/* multiselect chips */
span[data-baseweb="tag"] {{
  background-color: rgba(99,102,241,0.14) !important;
  color: #4338CA !important;
  border: 1px solid rgba(99,102,241,0.40) !important;
  font-weight: 600 !important;
}}
span[data-baseweb="tag"] svg {{ fill: #4338CA !important; }}

/* ---------- Themed HTML data table (follows app theme) ---------- */
.dz-table-wrap {{
  max-height: 320px; overflow: auto;
  border: 1px solid var(--border); border-radius: 12px;
  background: var(--bg2);
}}
.dz-table {{ width: 100%; border-collapse: collapse; font-size: .85rem;
  font-family: 'Inter', sans-serif; }}
.dz-table thead th {{ position: sticky; top: 0; z-index: 1;
  background: var(--card); color: var(--text) !important; font-weight: 600;
  text-align: left; padding: 9px 14px; white-space: nowrap;
  border-bottom: 1px solid var(--border); backdrop-filter: blur(6px); }}
.dz-table tbody td {{ color: var(--text) !important; padding: 7px 14px;
  border-bottom: 1px solid var(--border); white-space: nowrap; }}
.dz-table tbody tr:nth-child(even) td {{ background: rgba(127,127,127,0.05); }}
.dz-table tbody tr:hover td {{ background: rgba(59,130,246,0.10); }}

/* ---------- Download / secondary buttons follow the app theme ---------- */
[data-testid="stDownloadButton"] button,
button[kind="secondary"], button[data-testid="baseButton-secondary"] {{
  background: var(--card) !important;
  color: var(--text) !important;
  border: 1px solid var(--border) !important;
  border-radius: 12px !important;
  font-weight: 600;
}}
[data-testid="stDownloadButton"] button:hover,
button[kind="secondary"]:hover {{
  border-color: var(--accent) !important;
  color: var(--accent) !important;
}}

/* ---------- Frame Plotly charts with a clean themed border ---------- */
/* NB: no padding here — padding made the chart render wider than the visible
   frame, clipping the right edge of the plot. overflow:hidden + box-sizing
   keep the rounded border clean without cutting off content. */
[data-testid="stPlotlyChart"] {{
  border: 1px solid var(--border); border-radius: 16px;
  background: var(--bg2); box-sizing: border-box;
  box-shadow: 0 8px 30px rgba(0,0,0,0.14); overflow: hidden;
}}
[data-testid="stPlotlyChart"] > div,
[data-testid="stPlotlyChart"] .js-plotly-plot {{ width: 100% !important; }}

/* ============================================================
   SIDEBAR BRAND BLOCK
   ============================================================ */
.brand {{ display:flex; align-items:center; gap:13px; padding:8px 4px 4px; }}
.brand-logo {{
  font-size:2.1rem; line-height:1;
  filter: drop-shadow(0 6px 14px rgba(37,99,235,0.35));
}}
.brand-txt {{ display:flex; flex-direction:column; }}
.brand-title {{
  font-family:'Sora', sans-serif; font-weight:800; font-size:1.4rem; line-height:1;
  letter-spacing:-0.5px;
  background:linear-gradient(120deg, var(--accent) 10%, var(--accent2) 90%);
  background-size:200% auto; -webkit-background-clip:text; background-clip:text;
  -webkit-text-fill-color:transparent;
}}
.brand-sub {{
  font-size:.72rem; letter-spacing:5px; font-weight:700; margin-top:4px;
  color:var(--muted);
}}

/* ============================================================
   RED / GREEN ANIMATED TOGGLES  (off = red, on = green)
   Streamlit st.toggle renders a BaseWeb checkbox in "toggle" style.
   ============================================================ */
/* the track */
label[data-baseweb="checkbox"] > div:first-child,
[data-testid="stToggle"] label > div:first-child {{
  background: #EF4444 !important;            /* OFF = red  */
  border-color: #EF4444 !important;
  transition: background .35s ease, box-shadow .35s ease !important;
  box-shadow: 0 0 0 0 rgba(239,68,68,0.0);
}}
/* checked -> green (works in modern engines via :has) */
label[data-baseweb="checkbox"]:has(input:checked) > div:first-child,
[data-testid="stToggle"] label:has(input:checked) > div:first-child {{
  background: #22C55E !important;            /* ON = green */
  border-color: #22C55E !important;
  box-shadow: 0 0 12px rgba(34,197,94,0.55) !important;
}}
/* the sliding knob */
label[data-baseweb="checkbox"] > div:first-child > div {{
  transition: transform .35s cubic-bezier(.2,.8,.2,1), box-shadow .3s !important;
  box-shadow: 0 2px 6px rgba(0,0,0,0.30) !important;
}}
/* gentle pulse when toggled on */
label[data-baseweb="checkbox"]:has(input:checked) > div:first-child {{
  animation: togglePop .4s ease; }}
@keyframes togglePop {{ 0%{{transform:scale(1);}} 45%{{transform:scale(1.12);}} 100%{{transform:scale(1);}} }}

/* ============================================================
   EXTRA UI ANIMATIONS  (applied app-wide, every section)
   ============================================================ */
@keyframes popIn {{ from {{opacity:0; transform:scale(0.96) translateY(10px);}} to {{opacity:1; transform:scale(1) translateY(0);}} }}
@keyframes slideRight {{ from {{opacity:0; transform:translateX(-22px);}} to {{opacity:1; transform:translateX(0);}} }}
@keyframes underline {{ from {{ width:0; }} to {{ width:52px; }} }}

/* section headings slide in with an animated accent underline */
.block-container h2, .block-container h3 {{ animation: slideRight .5s cubic-bezier(.2,.8,.2,1) both; position:relative; }}
.block-container h2::after, .block-container h3::after {{
  content:""; display:block; height:3px; margin-top:8px; border-radius:3px;
  background:linear-gradient(90deg, var(--accent), var(--accent2));
  animation: underline .7s .15s cubic-bezier(.2,.8,.2,1) both;
}}
.block-container h4 {{ animation: fadeUp .45s both; }}

/* content blocks fade/pop in as they render */
[data-testid="stPlotlyChart"], .dz-table-wrap, [data-testid="stDataFrame"],
[data-testid="stMetric"], [data-testid="stAlert"], .stDownloadButton {{
  animation: popIn .55s cubic-bezier(.2,.8,.2,1) both;
}}
[data-testid="stMetric"] {{ transition: transform .3s ease, box-shadow .3s ease; border-radius:14px; padding:6px 10px; }}
[data-testid="stMetric"]:hover {{ transform:translateY(-4px); box-shadow:0 10px 26px rgba(37,99,235,0.14); }}

/* buttons get a sheen + lift on hover */
.stButton > button, .stDownloadButton button {{ position:relative; overflow:hidden; }}
.stButton > button::after {{
  content:""; position:absolute; top:0; left:-120%; width:60%; height:100%;
  background:linear-gradient(120deg, transparent, rgba(255,255,255,0.45), transparent);
  transform:skewX(-20deg); transition:left .6s ease;
}}
.stButton > button:hover::after {{ left:140%; }}

/* tabs + radio options animate in */
[data-baseweb="tab"] {{ transition: color .25s ease, border-color .25s ease; }}
[data-baseweb="tab"]:hover {{ color: var(--accent) !important; }}
[data-testid="stWidgetLabel"] {{ animation: fadeUp .4s both; }}

/* file uploader dropzone pulses subtly to invite a drop */
[data-testid="stFileUploaderDropzone"] {{
  border:2px dashed var(--border) !important; border-radius:16px !important;
  transition: border-color .3s ease, background .3s ease, transform .3s ease;
}}
[data-testid="stFileUploaderDropzone"]:hover {{
  border-color: var(--accent) !important; transform: translateY(-2px);
  background: rgba(37,99,235,0.04) !important;
}}

/* ============================================================
   PREMIUM MOTION & DEPTH  (interaction-based, so it doesn't
   re-flash on every Streamlit rerun)
   ============================================================ */
.glass {{ transition: transform .35s cubic-bezier(.2,.8,.2,1), box-shadow .35s, border-color .35s; }}
.glass:hover {{
  transform: translateY(-6px) scale(1.004);
  border-color: rgba(99,102,241,0.45);
  box-shadow: 0 22px 60px rgba(99,102,241,0.20), 0 0 0 1px rgba(99,102,241,0.10);
}}
/* glowing aura behind active insight cards */
.insight-card {{ position: relative; }}
.insight-card::before {{
  content:""; position:absolute; inset:-1px; border-radius:18px; z-index:-1;
  background: linear-gradient(120deg, rgba(99,102,241,0.30), rgba(6,182,212,0.30));
  opacity:0; filter: blur(16px); transition: opacity .45s;
}}
.insight-card:hover::before {{ opacity:1; }}
/* KPI glow */
.kpi {{ transition: transform .3s ease, box-shadow .3s ease; }}
.kpi:hover {{ transform: translateY(-4px); box-shadow: 0 16px 40px rgba(99,102,241,0.18); }}
.kpi .value {{ text-shadow: 0 0 22px rgba(99,102,241,0.16); }}
/* button micro-interactions */
.stButton > button:hover {{ box-shadow: 0 14px 34px rgba(99,102,241,0.40); transform: translateY(-2px); }}
.stButton > button:active {{ transform: translateY(0) scale(.99); }}
/* metric cards lift + glow */
[data-testid="stMetric"] {{ transition: transform .3s ease, box-shadow .3s ease; border-radius:14px; }}
[data-testid="stMetric"]:hover {{ transform: translateY(-3px); box-shadow: 0 12px 30px rgba(99,102,241,0.16); }}
/* AI / processing spinner glow */
.stSpinner > div {{ filter: drop-shadow(0 0 8px rgba(99,102,241,0.45)); }}
/* focus glow on inputs */
div[data-baseweb="select"]:focus-within > div,
div[data-baseweb="input"]:focus-within {{
  box-shadow: 0 0 0 3px rgba(99,102,241,0.18) !important;
  border-color: var(--accent) !important;
}}
/* loading skeleton shimmer (for placeholder blocks) */
@keyframes shimmer2 {{ 0% {{background-position:-450px 0;}} 100% {{background-position:450px 0;}} }}
.skeleton {{
  background: linear-gradient(90deg, rgba(0,0,0,0.04) 25%, rgba(99,102,241,0.12) 37%, rgba(0,0,0,0.04) 63%);
  background-size: 900px 100%; animation: shimmer2 1.4s infinite linear; border-radius:10px; min-height:18px;
}}

/* ============================================================
   ✦✦  CINEMATIC UI OVERHAUL  ✦✦
   ============================================================ */

/* custom gradient scrollbar */
::-webkit-scrollbar {{ width: 10px; height: 10px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{
  background: linear-gradient(180deg, var(--accent), var(--accent2));
  border-radius: 999px; border: 2px solid transparent; background-clip: padding-box;
}}

/* page content eases in (one block, not per-element flashing) */
.block-container {{ padding-top: 1.6rem; }}

/* ---- Kinetic gradient headings ---- */
.block-container h1, .block-container h2 {{
  font-family:'Sora',sans-serif !important; font-weight:800 !important;
  letter-spacing:-1px; line-height:1.15;
  background: linear-gradient(120deg, #16162B 0%, var(--accent) 55%, var(--accent2) 100%);
  -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent;
}}
.block-container h2 {{ font-size: 2.05rem; }}
.block-container h2::after {{
  content:""; display:block; width:64px; height:4px; margin-top:11px; border-radius:4px;
  background:linear-gradient(90deg,var(--accent),var(--accent2));
  box-shadow:0 0 18px rgba(99,102,241,.55);
  animation: lineGrow .7s cubic-bezier(.2,.8,.2,1) both;
}}
@keyframes lineGrow {{ from {{width:0; opacity:0;}} to {{width:64px; opacity:1;}} }}
.block-container h3 {{ font-family:'Sora',sans-serif !important; font-weight:700 !important;
  color: var(--text); letter-spacing:-.3px; }}

/* ---- Sidebar: frosted command panel ---- */
section[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, rgba(255,255,255,.82), rgba(244,245,251,.82)) !important;
  backdrop-filter: blur(16px) saturate(130%);
  border-right: 1px solid rgba(99,102,241,.16);
  box-shadow: 8px 0 44px rgba(99,102,241,.07);
}}
/* nav radio -> menu items */
section[data-testid="stSidebar"] [data-testid="stRadio"] > div {{ gap: 5px; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label {{
  padding: 10px 14px; border-radius: 12px; cursor:pointer; font-weight:600;
  transition: background .25s, transform .2s, box-shadow .25s, color .2s;
}}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
  background: rgba(99,102,241,.08); transform: translateX(4px);
}}
section[data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {{ display:none; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
  background: linear-gradient(120deg, rgba(99,102,241,.18), rgba(6,182,212,.14));
  box-shadow: inset 3px 0 0 var(--accent), 0 8px 20px rgba(99,102,241,.14);
}}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p {{
  color: var(--accent) !important; font-weight:700 !important;
}}

/* ---- KPI cards: dramatic + gentle breathing ---- */
.kpi {{ position:relative; overflow:hidden; border-radius:20px;
  animation: breathe 7s ease-in-out infinite; }}
@keyframes breathe {{ 0%,100% {{transform:translateY(0);}} 50% {{transform:translateY(-3px);}} }}
.kpi::before {{ content:""; position:absolute; top:0; left:0; right:0; height:3px;
  background:linear-gradient(90deg,var(--accent),var(--accent2),#A855F7); }}
.kpi .value {{ font-size:2.5rem; }}
.kpi:hover {{ animation-play-state: paused; }}

/* ---- Buttons: gradient, glow, lift ---- */
.stButton > button, .stDownloadButton button,
div[data-testid="stFormSubmitButton"] button {{
  border-radius: 14px !important; font-weight:700 !important; letter-spacing:.2px;
  transition: transform .2s, box-shadow .3s, filter .2s;
}}
.stButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] button {{
  background: linear-gradient(120deg, var(--accent), var(--accent2)) !important;
  color:#fff !important; border:none !important;
  box-shadow: 0 10px 28px rgba(99,102,241,.34);
}}
.stButton > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] button:hover {{
  filter: brightness(1.06); transform: translateY(-2px);
  box-shadow: 0 16px 38px rgba(99,102,241,.46);
}}

/* ---- Glass cards: rounder, layered ---- */
.glass {{ border-radius: 20px; }}

/* ---- Dividers as soft gradient lines ---- */
hr, [data-testid="stDivider"] hr {{
  border:none !important; height:1px !important;
  background:linear-gradient(90deg, transparent, rgba(99,102,241,.45), transparent) !important;
}}

/* ---- Expanders: glass header ---- */
[data-testid="stExpander"] {{
  border:1px solid rgba(99,102,241,.16) !important; border-radius:16px !important;
  overflow:hidden; background: rgba(255,255,255,.5); backdrop-filter: blur(8px);
}}
[data-testid="stExpander"] summary {{ font-weight:600; }}
[data-testid="stExpander"] summary:hover {{ color: var(--accent); }}

/* ---- st.metric as a glass tile ---- */
[data-testid="stMetric"] {{
  background: var(--card); border:1px solid var(--border);
  border-radius:16px; padding:14px 18px; backdrop-filter: blur(8px);
}}
[data-testid="stMetricValue"] {{ font-family:'Sora',sans-serif !important; font-weight:800 !important; }}

/* ---- Tabs ---- */
[data-baseweb="tab-list"] {{ gap: 6px; }}
[data-baseweb="tab"] {{ border-radius:10px 10px 0 0; font-weight:600; }}

/* ---- Caption polish ---- */
[data-testid="stCaptionContainer"] {{ opacity:.92; }}

/* hide default chrome */
#MainMenu, footer, header {{ visibility:hidden; }}
</style>
"""
