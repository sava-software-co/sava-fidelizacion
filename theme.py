"""Single source of visual identity: SAVA light design system + per-business accent.

White page, very light grey-blue surfaces, navy headings, SAVA blue and the green "etiqueta"
chip. The business accent color tints the loyalty card and the primary actions; it always goes
through ``colors.readable_accent`` first, so a white or pastel business color never produces an
unreadable button on the white page (it is deepened, or falls back to SAVA blue).

Responsive by CSS only: phones get one compact column with 48 px tap targets; from 900 px the
container widens per page kind (``.sava-page-*`` marker) and ``st.columns`` sit side by side.

Only native selectors (data-testid / semantic tags / ``.st-key-*`` / our own classes); never
``.st-emotion-cache-*``. All animation is CSS-only and switched off under
``prefers-reduced-motion``.
"""

from __future__ import annotations

from sava_loyalty.colors import ink_for, readable_accent, rgb_triplet

BG = "#FFFFFF"
SURFACE = "#F4F7FB"
NAVY = "#0B1B3A"
ACCENT = "#2563EB"  # SAVA blue
TEXT = "#1E293B"
MUTED = "#475569"
SUCCESS = "#15803D"
GOLD = "#FBBF24"
PLOTLY_TEMPLATE = "plotly_white"

# Page kinds -> marker class emitted by ui.bootstrap.page_setup (drives the desktop width).
PAGE_CUSTOMER = "customer"
PAGE_STAFF = "staff"
PAGE_ADMIN = "admin"

_BASE = """
<style>
:root {
  --bg: #FFFFFF; --surface: #F4F7FB; --surface-2: #EAF0FA; --line: #E2E8F0; --line-strong: #CBD5E1;
  --navy: #0B1B3A; --text: #1E293B; --muted: #475569; --sava: #2563EB; --sava-rgb: 37, 99, 235;
  --accent: __ACCENT__; --accent-rgb: __ACCENT_RGB__; --accent-ink: __ACCENT_INK__;
  --ok: #15803D; --ok-bg: #DCFCE7; --ok-ink: #166534; --gold: #FBBF24; --bad: #B91C1C;
  --radius: 18px; --ease: cubic-bezier(.22,1,.36,1);
  --shadow-sm: 0 1px 2px rgba(15,23,42,.05);
  --shadow: 0 1px 2px rgba(15,23,42,.05), 0 8px 24px rgba(15,23,42,.07);
  --shadow-lg: 0 2px 4px rgba(15,23,42,.05), 0 18px 48px rgba(15,23,42,.12);
  --font: Inter, "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-head: Poppins, Inter, "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif;
  --page-max: 1080px;
}

/* ---------- page canvas ---------- */
[data-testid="stApp"] {
  background: radial-gradient(1100px 360px at 50% -140px, rgba(var(--sava-rgb),.10), transparent 70%), var(--bg);
  color: var(--text); font-family: var(--font);
}
[data-testid="stAppViewContainer"], [data-testid="stApp"] p, [data-testid="stApp"] label,
[data-testid="stApp"] li { font-family: var(--font); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display: none; }
[data-testid="stMainBlockContainer"] {
  max-width: var(--page-max); margin: 0 auto; padding: 1.1rem .9rem 2.6rem;
  animation: sava-fade .45s var(--ease) both; }
[data-testid="stSidebarNav"] { display: none; }
h1, h2, h3, .sava-h { color: var(--navy); font-family: var(--font-head); letter-spacing: -.015em; }
a { color: #1D4ED8; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--muted); }

/* ---------- SAVA top bar (every page) ---------- */
.sava-topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 8px 2px 12px; margin-bottom: 6px; border-bottom: 1px solid var(--line); }
.sava-topbar-brand { display: flex; align-items: center; gap: 10px; text-decoration: none; }
.sava-topbar img { height: 30px; width: auto; display: block; }
.sava-topbar-name { color: var(--navy); font-weight: 700; font-size: .86rem; line-height: 1.15; }
.sava-topbar-name small { display: block; color: var(--muted); font-weight: 500; font-size: .72rem; }
.sava-etiqueta { display: inline-flex; align-items: center; gap: 7px; padding: 5px 12px;
  border-radius: 999px; background: var(--ok-bg); color: var(--ok-ink); font-size: .72rem;
  font-weight: 700; letter-spacing: .06em; text-transform: uppercase; white-space: nowrap; }
.sava-etiqueta::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: #22C55E;
  box-shadow: 0 0 0 0 rgba(34,197,94,.5); animation: sava-ping 2.2s infinite; }

/* ---------- hero / brand ---------- */
.sava-hero { text-align: center; padding: 1rem 0 .3rem; animation: sava-up .55s var(--ease) both; }
.sava-hero-logo { width: 84px; height: 84px; margin: 0 auto 12px; border-radius: 24px;
  display: flex; align-items: center; justify-content: center; overflow: hidden;
  background: #fff; border: 1px solid var(--line); box-shadow: var(--shadow); }
.sava-hero-logo img { width: 100%; height: 100%; object-fit: cover; }
.sava-hero-logo img.sava-bird { width: 66%; height: auto; object-fit: contain; }
.sava-hero h1 { font-size: 1.8rem; line-height: 1.15; margin: 0; padding: 0; font-weight: 800; color: var(--navy); }
.sava-hero p { margin: .45rem auto 0; color: var(--muted); max-width: 34ch; font-size: 1rem; }
.sava-eyebrow { display: inline-flex; align-items: center; gap: 8px; padding: 5px 13px;
  border-radius: 999px; background: var(--ok-bg); color: var(--ok-ink); font-size: .72rem;
  font-weight: 700; letter-spacing: .1em; text-transform: uppercase; margin-bottom: 12px; }
.sava-eyebrow::before { content: ""; width: 7px; height: 7px; border-radius: 50%;
  background: #22C55E; box-shadow: 0 0 0 0 rgba(34,197,94,.5); animation: sava-ping 2.2s infinite; }

/* ---------- steps / chips ---------- */
.sava-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 12px 0 16px; }
.sava-step { text-align: center; padding: 12px 6px; border-radius: 16px; border: 1px solid var(--line);
  background: var(--surface); color: var(--text); font-size: .8rem; font-weight: 600; line-height: 1.25;
  animation: sava-up .55s var(--ease) both; animation-delay: calc(var(--d, 0) * 90ms + 120ms); }
.sava-step b { display: grid; place-items: center; width: 28px; height: 28px; margin: 0 auto 6px;
  border-radius: 50%; background: rgb(var(--accent-rgb)); color: var(--accent-ink); font-size: .85rem; }
.sava-chip { display: inline-block; padding: 4px 11px; border-radius: 999px; font-size: .78rem;
  font-weight: 700; color: var(--navy); background: rgba(var(--accent-rgb),.10);
  border: 1px solid rgba(var(--accent-rgb),.30); }

/* ---------- panels / forms / expanders ---------- */
.sava-panel, [data-testid="stForm"], [data-testid="stExpander"] {
  background: #fff; border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow); }
.sava-panel { padding: 16px; margin: 10px 0; color: var(--text); animation: sava-up .45s var(--ease) both; }
.sava-panel b { color: var(--navy); }
[data-testid="stForm"] { padding: 16px 14px 12px; }
[data-testid="stExpander"] details { border: 0; }
[data-testid="stExpander"] summary { font-weight: 600; color: var(--navy); min-height: 48px; }
.sava-note, [data-testid="stMarkdownContainer"] p.sava-note { color: var(--muted); font-size: .84rem; margin: 0 0 6px; }
[data-testid="stForm"] [data-testid="stMarkdownContainer"] p { font-size: .92rem; }
.sava-h { font-size: 1.06rem; font-weight: 700; margin: 2px 0 4px; }

/* ---------- inputs / buttons (tap targets >= 48 px) ---------- */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input, textarea {
  border-radius: 12px; font-size: 1.05rem; min-height: 3rem; color: var(--navy); background: #fff; }
[data-testid="stTextInput"] [data-baseweb="input"], [data-testid="stNumberInput"] [data-baseweb="input"] {
  border-radius: 12px; border-color: var(--line-strong); background: #fff; }
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stNumberInput"] [data-baseweb="input"]:focus-within {
  border-color: rgb(var(--accent-rgb)); box-shadow: 0 0 0 3px rgba(var(--accent-rgb),.20); }
[data-testid="stTextInput"] label p, [data-testid="stNumberInput"] label p,
[data-testid="stWidgetLabel"] p { font-weight: 600; color: var(--navy); }
[data-testid="stCheckbox"] label { min-height: 44px; align-items: center; }
[data-testid^="stBaseButton"] { border-radius: 12px; min-height: 3rem; font-weight: 700;
  transition: transform .18s var(--ease), box-shadow .18s var(--ease), background .18s, border-color .18s; }
[data-testid^="stBaseButton"]:hover { transform: translateY(-1px); }
[data-testid^="stBaseButton"]:active { transform: translateY(1px) scale(.99); }
[data-testid^="stBaseButton"]:focus-visible { outline: 3px solid rgba(var(--accent-rgb),.45); outline-offset: 2px; }
[data-testid^="stBaseButton-primary"] {
  background: linear-gradient(135deg, rgb(var(--accent-rgb)), color-mix(in srgb, rgb(var(--accent-rgb)) 82%, #0B1B3A));
  color: var(--accent-ink); border: 0; box-shadow: 0 6px 18px rgba(var(--accent-rgb),.28); }
[data-testid^="stBaseButton-primary"] p { color: var(--accent-ink); }
[data-testid^="stBaseButton-primary"]:hover { color: var(--accent-ink); box-shadow: 0 10px 26px rgba(var(--accent-rgb),.36); }
[data-testid^="stBaseButton-secondary"] { background: #fff; color: var(--navy); border: 1px solid var(--line-strong);
  box-shadow: var(--shadow-sm); }
[data-testid^="stBaseButton-secondary"]:hover { border-color: rgb(var(--accent-rgb)); color: var(--navy); }
[data-testid="stLinkButton"] a { border-radius: 12px; min-height: 3rem; font-weight: 700; }
a.sava-btn { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 3rem;
  padding: 0 18px; border-radius: 12px; font-weight: 700; text-decoration: none; color: #fff;
  transition: transform .18s var(--ease), filter .18s; }
a.sava-btn:hover { transform: translateY(-2px); filter: brightness(1.05); }
a.sava-btn.wa { background: #25D366; color: #052E16; }
a.sava-btn.ig { background: linear-gradient(45deg, #B4277A, #7B2FBE); color: #fff; }
a.sava-btn.ghost { background: #fff; color: var(--navy); border: 1px solid var(--line-strong); }

/* ---------- tabs (Streamlit 1.68 uses react-aria: data-testid="stTab") ---------- */
[data-testid="stTabs"] [role="tablist"] { gap: 6px; flex-wrap: wrap; box-shadow: none;
  background: var(--surface); padding: 5px; border-radius: 14px; border: 1px solid var(--line); }
[data-testid="stTab"] { border-radius: 10px; padding: 10px 14px; min-height: 44px; height: auto; flex: 1 1 auto;
  justify-content: center; color: var(--muted); font-weight: 600; transition: background .2s, color .2s; }
[data-testid="stTab"] p { font-weight: 600; font-size: .92rem; margin: 0; color: inherit; }
[data-testid="stTab"]:hover { color: var(--navy); background: #fff; }
[data-testid="stTab"][aria-selected="true"] { background: rgb(var(--accent-rgb)); color: var(--accent-ink);
  box-shadow: 0 4px 12px rgba(var(--accent-rgb),.25); }
[data-testid="stTab"][aria-selected="true"] p { color: var(--accent-ink); }
.react-aria-SelectionIndicator, [data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }
[data-testid="stTabs"] [role="tabpanel"] { padding-top: 14px; }

/* ---------- rows that must stay on one line on phones (container key => .st-key-*) ---------- */
.st-key-staffnav [data-testid="stHorizontalBlock"], .st-key-sessionbar [data-testid="stHorizontalBlock"] {
  flex-wrap: nowrap; gap: 8px; }
.st-key-staffnav [data-testid="stColumn"], .st-key-sessionbar [data-testid="stColumn"] { min-width: 0; }
.st-key-staffnav [data-testid="stPageLink"], .st-key-staffnav [data-testid="stPageLink-NavLink"],
.st-key-staffnav [data-testid="stPageLink"] a { width: 100%; display: flex; }
.st-key-staffnav [data-testid="stPageLink"] a { padding: 10px 8px; min-height: 44px; justify-content: center; }
.st-key-staffnav [data-testid="stPageLink"] p { font-size: .82rem; white-space: nowrap; }

/* ---------- narrow blocks inside a wide page (phone lookup, registration, landing CTA) ---------- */
[class*="st-key-narrow"] { width: 100%; max-width: 560px; margin-left: auto; margin-right: auto; }

/* ---------- the one main call to action (landing) ---------- */
.st-key-cta [data-testid^="stBaseButton-primary"] { min-height: 3.5rem; font-size: 1.08rem;
  box-shadow: 0 10px 28px rgba(var(--accent-rgb),.34); }

/* ---------- metrics / alerts / nav links ---------- */
[data-testid="stMetric"] { background: #fff; border: 1px solid var(--line); border-radius: 16px;
  padding: 14px 16px; box-shadow: var(--shadow-sm); }
[data-testid="stMetricValue"] { font-weight: 800; color: var(--navy); }
[data-testid="stAlert"] { border-radius: 14px; }
[data-testid="stPageLink"] a { border-radius: 12px; border: 1px solid var(--line); background: #fff;
  padding: 12px 14px; min-height: 48px; box-shadow: var(--shadow-sm);
  transition: transform .18s var(--ease), border-color .18s; }
[data-testid="stPageLink"] a:hover { transform: translateY(-2px); border-color: rgb(var(--accent-rgb)); }
[data-testid="stPageLink"] a[aria-current="page"] { background: rgba(var(--accent-rgb),.10);
  border-color: rgba(var(--accent-rgb),.55); }
[data-testid="stPageLink"] p { font-weight: 600; font-size: .9rem; color: var(--navy); }
[data-testid="stProgress"] > div > div > div > div { background: rgb(var(--accent-rgb)); }
[data-testid="stDataFrame"] { border-radius: 14px; overflow: hidden; border: 1px solid var(--line); }

/* ---------- loyalty card (white card, band in the business color, SAVA seal) ---------- */
.sava-card { position: relative; overflow: hidden; border-radius: 24px; margin: 10px 0 14px;
  background: #fff; border: 1px solid var(--line); box-shadow: var(--shadow-lg);
  animation: sava-up .65s var(--ease) both; }
.sava-card-band { position: relative; overflow: hidden; display: flex; justify-content: space-between;
  align-items: center; gap: 12px; padding: 16px 18px; color: var(--accent-ink);
  background:
    radial-gradient(320px 140px at 100% 0%, rgba(255,255,255,.22), transparent 70%),
    linear-gradient(135deg, var(--accent), color-mix(in srgb, var(--accent) 72%, #0B1B3A)); }
.sava-card-shine { position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(115deg, transparent 35%, rgba(255,255,255,.18) 50%, transparent 65%);
  transform: translateX(-120%); animation: sava-shine 5.5s ease-in-out 1.2s infinite; }
.sava-card-head { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.sava-card-title { font-size: .8rem; letter-spacing: .12em; text-transform: uppercase; font-weight: 700;
  color: var(--accent-ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sava-card-holder { font-size: 1.05rem; font-weight: 700; color: var(--accent-ink); }
.sava-card-count { font-size: 1.6rem; font-weight: 800; color: var(--accent-ink); font-variant-numeric: tabular-nums; }
.sava-card-body { padding: 16px 16px 14px; }
.sava-stamps { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin: 4px 0 16px; }
.sava-stamp { width: var(--sz, 54px); height: var(--sz, 54px); border-radius: 50%; display: grid;
  place-items: center; font-weight: 800; font-size: calc(var(--sz, 54px) * .36); color: #556274;
  border: 2px dashed rgba(var(--accent-rgb),.40); background: rgba(var(--accent-rgb),.05); }
.sava-stamp[data-state="filled"] { border: 0; color: var(--accent-ink); font-size: calc(var(--sz, 54px) * .42);
  background: radial-gradient(circle at 30% 25%, rgba(255,255,255,.45), transparent 45%), var(--accent);
  box-shadow: 0 6px 16px rgba(var(--accent-rgb),.35);
  animation: sava-pop .55s var(--ease) both; animation-delay: calc(var(--i) * 110ms + 250ms); }
.sava-stamp[data-next="1"] { border: 2px solid var(--accent); color: var(--navy);
  animation: sava-ring 2s ease-in-out 1s infinite; }
.sava-meter { height: 10px; border-radius: 99px; background: #E2E8F0; overflow: hidden; }
.sava-meter span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, color-mix(in srgb, var(--accent) 70%, #fff), var(--accent));
  animation: sava-fill 1.1s var(--ease) .3s both; }
.sava-card-foot { display: flex; justify-content: space-between; align-items: center; gap: 10px;
  margin-top: 14px; font-size: .95rem; }
.sava-reward { font-weight: 700; color: var(--navy); }
.sava-seal { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px 4px 8px; border-radius: 999px;
  background: var(--navy); color: #fff; font-size: .68rem; font-weight: 800; letter-spacing: .14em; flex: none; }
.sava-seal-dot { width: 8px; height: 8px; border-radius: 50%; background: #60A5FA; box-shadow: 0 0 0 2px rgba(96,165,250,.3); }

/* ---------- progress panel next to the card ---------- */
.sava-mini { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 10px 0 12px; }
.sava-mini div { text-align: center; padding: 10px 4px; border-radius: 14px; background: var(--surface);
  border: 1px solid var(--line); }
.sava-mini b { display: block; font-size: 1.45rem; font-weight: 800; color: var(--navy); line-height: 1.1;
  font-variant-numeric: tabular-nums; }
.sava-mini span { font-size: .74rem; color: var(--muted); font-weight: 600; }
.sava-next-step { display: flex; gap: 10px; align-items: flex-start; padding: 12px; border-radius: 14px;
  background: rgba(var(--accent-rgb),.07); border: 1px solid rgba(var(--accent-rgb),.25); font-size: .92rem; }
.sava-next-step i { font-style: normal; font-size: 1.2rem; line-height: 1.2; }
.sava-next-step b { display: block; color: var(--navy); }

/* ---------- reward banner + confetti ---------- */
.sava-banner { position: relative; overflow: hidden; text-align: center; border-radius: 18px;
  padding: 18px 14px; margin: 10px 0; font-weight: 800; font-size: 1.1rem; color: #3B2A00;
  background: linear-gradient(135deg, #FEF3C7, #FCD34D 55%, #FBBF24);
  border: 1px solid #F59E0B; box-shadow: 0 12px 30px rgba(245,158,11,.25); animation: sava-pop .7s var(--ease) both; }
.sava-banner small { display: block; font-weight: 600; color: #5B4300; margin-top: 4px; font-size: .86rem; }
.sava-confetti { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
.sava-confetti i { position: absolute; top: -12px; left: calc(var(--x) * 1%); width: 8px; height: 14px;
  border-radius: 2px; background: var(--c); opacity: 0; animation: sava-fall 2.6s ease-in calc(var(--x) * 18ms) 2; }

/* ---------- customer preview, results ---------- */
.sava-person { display: flex; align-items: center; gap: 14px; padding: 12px 14px; margin: 8px 0 12px;
  border-radius: 16px; background: #fff; border: 1px solid var(--line); box-shadow: var(--shadow-sm);
  animation: sava-up .4s var(--ease) both; }
.sava-avatar { width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center; overflow: hidden;
  font-weight: 800; background: rgb(var(--accent-rgb)); color: var(--accent-ink); flex: none; }
.sava-person b { display: block; font-size: 1.05rem; color: var(--navy); }
.sava-person span { color: var(--muted); font-size: .88rem; }
.sava-person .sava-chip { margin-left: auto; white-space: nowrap; }
.sava-result { text-align: center; padding: 20px 14px 16px; border-radius: 20px; margin: 10px 0;
  border: 1px solid #86EFAC; background: #F0FDF4; animation: sava-pop .6s var(--ease) both; }
.sava-result.bad { border-color: #FCA5A5; background: #FEF2F2; }
.sava-result h3 { margin: 10px 0 4px; font-size: 1.35rem; color: var(--navy); }
.sava-result p { margin: 0; color: var(--text); }
.sava-check { width: 64px; height: 64px; margin: 0 auto; }
.sava-check circle { fill: none; stroke: var(--ok); stroke-width: 4; stroke-dasharray: 190;
  stroke-dashoffset: 190; animation: sava-draw .7s var(--ease) forwards; }
.sava-check path { fill: none; stroke: var(--ok); stroke-width: 5; stroke-linecap: round;
  stroke-linejoin: round; stroke-dasharray: 50; stroke-dashoffset: 50; animation: sava-draw .5s var(--ease) .55s forwards; }
.sava-result.bad .sava-check circle, .sava-result.bad .sava-check path { stroke: var(--bad); }

/* ---------- one-time code ---------- */
.sava-code-wrap { text-align: center; padding: 20px 12px 18px; border-radius: 22px; margin: 10px 0;
  background: #fff; border: 2px solid rgba(var(--accent-rgb),.45); box-shadow: var(--shadow);
  animation: sava-pop .5s var(--ease) both; }
.sava-code-label { color: var(--muted); font-size: .78rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; }
.sava-code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 3.4rem;
  font-weight: 800; letter-spacing: .14em; padding-left: .14em; line-height: 1.15; margin: 6px 0 12px;
  color: var(--navy); }
.sava-ttl { height: 10px; border-radius: 99px; background: #E2E8F0; overflow: hidden; max-width: 420px; margin: 0 auto; }
.sava-ttl span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, #16A34A, #4ADE80); transition: width 1s linear; }
.sava-ttl.low span { background: linear-gradient(90deg, #F59E0B, #EF4444); }
.sava-ttl-text { margin-top: 8px; color: var(--text); font-weight: 600; font-size: .92rem; font-variant-numeric: tabular-nums; }

/* ---------- admin: checklist, KPIs, QR ---------- */
.sava-checklist { display: grid; gap: 8px; margin: 10px 0 16px; }
.sava-check-item { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 14px;
  border: 1px solid var(--line); background: #fff; box-shadow: var(--shadow-sm); color: var(--navy); }
.sava-check-item i { width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center;
  font-style: normal; font-weight: 800; font-size: .85rem; background: var(--surface-2); color: var(--navy); flex: none; }
.sava-check-item.done i { background: #22C55E; color: #052E16; }
.sava-check-item.todo { border-color: rgb(var(--accent-rgb)); box-shadow: 0 0 0 3px rgba(var(--accent-rgb),.12); }
.sava-check-item span { color: var(--muted); font-size: .85rem; display: block; }
.sava-kpis { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin: 6px 0 12px; }
.sava-kpi { position: relative; padding: 14px 14px 12px; border-radius: 16px; border: 1px solid var(--line);
  background: #fff; box-shadow: var(--shadow-sm); overflow: hidden;
  animation: sava-up .5s var(--ease) both; animation-delay: calc(var(--d, 0) * 80ms); }
.sava-kpi::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: rgb(var(--accent-rgb)); }
.sava-kpi b { display: block; font-size: 1.75rem; font-weight: 800; line-height: 1.1; color: var(--navy);
  font-variant-numeric: tabular-nums; }
.sava-kpi span { color: var(--muted); font-size: .82rem; font-weight: 600; }
.sava-qr { background: #fff; border-radius: 18px; padding: 12px; width: min(240px, 100%); margin: 8px auto;
  border: 1px solid var(--line); box-shadow: var(--shadow); }
.sava-qr svg { width: 100%; height: auto; display: block; }
.sava-link { word-break: break-all; font-size: .85rem; color: #1D4ED8; text-align: center; }

/* ---------- footer ---------- */
.sava-footer { margin-top: 36px; padding: 22px 16px 18px; text-align: center; border-radius: 22px;
  background: var(--surface); border: 1px solid var(--line); animation: sava-up .6s var(--ease) both; }
.sava-footer img.sava-wordmark { height: 36px; width: auto; }
.sava-footer-by { color: var(--muted); font-size: .82rem; font-weight: 600; margin-top: 8px; }
.sava-footer-lema { color: var(--navy); font-size: .95rem; font-weight: 600; margin: 8px auto 14px; max-width: 34ch; }
.sava-footer-links { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; max-width: 360px; margin: 0 auto; }
.sava-footer-links a.sava-btn { min-height: 2.9rem; font-size: .9rem; }

/* ---------- keyframes ---------- */
@keyframes sava-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes sava-up { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
@keyframes sava-pop { 0% { opacity: 0; transform: scale(.6); } 70% { transform: scale(1.06); }
  100% { opacity: 1; transform: scale(1); } }
@keyframes sava-ping { 70% { box-shadow: 0 0 0 8px rgba(34,197,94,0); } 100% { box-shadow: 0 0 0 0 rgba(34,197,94,0); } }
@keyframes sava-ring { 0%,100% { box-shadow: 0 0 0 0 rgba(var(--accent-rgb),.45); }
  50% { box-shadow: 0 0 0 8px rgba(var(--accent-rgb),0); } }
@keyframes sava-shine { 0%,55% { transform: translateX(-120%); } 100% { transform: translateX(120%); } }
@keyframes sava-fill { from { width: 0; } to { width: var(--pct); } }
@keyframes sava-draw { to { stroke-dashoffset: 0; } }
@keyframes sava-fall { 0% { opacity: 1; transform: translateY(0) rotate(0); }
  100% { opacity: 0; transform: translateY(230px) rotate(540deg); } }

/* ---------- phones: compact, one column, primary action always at hand ---------- */
@media (max-width: 639px) {
  .sava-topbar img { height: 26px; }
  .sava-topbar-name { display: none; }
  .sava-hero { padding-top: .6rem; }
  .sava-hero-logo { width: 68px; height: 68px; border-radius: 20px; margin-bottom: 10px; }
  .sava-hero h1 { font-size: 1.55rem; }
  .sava-hero p { font-size: .95rem; }
  .sava-steps { gap: 6px; margin: 10px 0 12px; }
  .sava-step { padding: 10px 4px; font-size: .74rem; }
  .sava-code { font-size: 2.7rem; }
  .sava-kpi b { font-size: 1.5rem; }
  .sava-kpis .sava-kpi:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .sava-card-body { padding: 14px 12px 12px; }
  .sava-footer { margin-top: 28px; }
}
@media (min-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding: 1.4rem 1.5rem 3rem; }
  .sava-kpis { grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }
}
/* ---------- desktop: wider canvas per page kind, side-by-side columns ---------- */
@media (min-width: 900px) {
  [data-testid="stMainBlockContainer"] { padding: 1.6rem 2.2rem 3.4rem; }
  [data-testid="stApp"]:has(.sava-page-customer) { --page-max: 1080px; }
  [data-testid="stApp"]:has(.sava-page-staff) { --page-max: 880px; }
  [data-testid="stApp"]:has(.sava-page-admin) { --page-max: 1240px; }
  /* admin: KPIs, checklist and charts use the full width; forms keep a readable column */
  [data-testid="stApp"]:has(.sava-page-admin) [data-testid="stTabs"] :is([data-testid="stForm"],
    [data-testid="stTextInput"], [data-testid="stNumberInput"], [data-testid="stSelectbox"]) { max-width: 820px; }
  .sava-hero { padding: 1.4rem 0 .6rem; }
  .sava-hero h1 { font-size: 2.35rem; }
  .sava-hero p { font-size: 1.08rem; max-width: 46ch; }
  .sava-step { padding: 16px 10px; font-size: .9rem; }
  .sava-checklist { grid-template-columns: repeat(2, 1fr); }
  .sava-kpis { grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; }
  .sava-kpi { padding: 18px 18px 16px; }
  .sava-kpi b { font-size: 2.1rem; }
  .sava-code { font-size: 4.2rem; }
  .sava-card-band { padding: 20px 22px; }
  .sava-card-body { padding: 20px 22px 18px; }
  .sava-stamps { gap: 14px; }
  .sava-footer { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 24px;
    text-align: left; padding: 20px 26px; }
  .sava-footer-lema { margin: 0; max-width: none; }
  .sava-footer-by { margin-top: 4px; }
  .sava-footer-links { width: 320px; margin: 0; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .001ms !important; animation-iteration-count: 1 !important;
    animation-delay: 0ms !important; transition-duration: .001ms !important; }
  .sava-confetti, .sava-card-shine { display: none; }
}
</style>
"""

_HIDE_SIDEBAR = """
<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] { display: none; }
</style>
"""


def accent_for(color: str) -> str:
    """Business color made safe for the white page (see ``colors.readable_accent``)."""
    return readable_accent(color, BG, fallback=ACCENT)


def css(accent: str = ACCENT, *, hide_sidebar: bool = False) -> str:
    """Full style block for a page. ``accent`` tints the card and primary actions."""
    color = accent_for(accent)
    r, g, b = rgb_triplet(color)
    block = (
        _BASE.replace("__ACCENT_RGB__", f"{r}, {g}, {b}")
        .replace("__ACCENT_INK__", ink_for(color))
        .replace("__ACCENT__", color)
    )
    return block + (_HIDE_SIDEBAR if hide_sidebar else "")


def page_marker(kind: str) -> str:
    """Invisible element that tells the CSS which desktop width this page uses."""
    safe = kind if kind in (PAGE_CUSTOMER, PAGE_STAFF, PAGE_ADMIN) else PAGE_CUSTOMER
    return f'<div class="sava-page-{safe}" aria-hidden="true"></div>'
