"""Single source of visual identity: SAVA design system + per-business accent.

Look and feel follows the SAVA site: deep navy background with a blue glow and a faint grid,
glass panels, gradient headlines, pill chips. The business accent color only tints the loyalty
card and the primary actions; the page chrome stays SAVA.

Only native selectors (data-testid / semantic tags / our own classes); never ``.st-emotion-cache-*``.
All animation is CSS-only and switched off under ``prefers-reduced-motion``.
"""

from __future__ import annotations

from sava_loyalty.colors import ink_for, rgb_triplet, safe_color

BG = "#050B18"
SURFACE = "#0F1A2E"
ACCENT = "#2563EB"
TEXT = "#FFFFFF"
MUTED = "#94A3B8"
SUCCESS = "#22C55E"
GOLD = "#FBBF24"

_BASE = """
<style>
:root {
  --bg: #050B18; --surface: #0F1A2E; --text: #F8FAFC; --muted: #94A3B8;
  --line: rgba(148,163,184,.18); --glass: rgba(255,255,255,.045);
  --accent: __ACCENT__; --accent-rgb: __ACCENT_RGB__; --accent-ink: __ACCENT_INK__;
  --ok: #22C55E; --gold: #FBBF24; --bad: #F87171;
  --radius: 20px; --ease: cubic-bezier(.22,1,.36,1);
  --font: Inter, "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif;
}

/* ---------- page canvas ---------- */
[data-testid="stApp"] {
  background:
    radial-gradient(900px 520px at 50% -8%, rgba(37,99,235,.34), transparent 62%),
    radial-gradient(600px 400px at 100% 35%, rgba(37,99,235,.10), transparent 70%),
    linear-gradient(rgba(148,163,184,.05) 1px, transparent 1px) 0 0 / 44px 44px,
    linear-gradient(90deg, rgba(148,163,184,.05) 1px, transparent 1px) 0 0 / 44px 44px,
    var(--bg);
  background-attachment: fixed;
  font-family: var(--font);
}
[data-testid="stAppViewContainer"], [data-testid="stApp"] p, [data-testid="stApp"] label,
[data-testid="stApp"] li { font-family: var(--font); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display: none; }
[data-testid="stMainBlockContainer"] {
  max-width: 560px; padding: 2.2rem 1.1rem 3rem; animation: sava-fade .5s var(--ease) both;
}
[data-testid="stSidebarNav"] { display: none; }
[data-testid="stSidebar"] { background: rgba(5,11,24,.92); border-right: 1px solid var(--line); }
h1, h2, h3 { letter-spacing: -.02em; }
a { color: #93C5FD; }

/* ---------- hero / brand ---------- */
.sava-hero { text-align: center; padding: 1.2rem 0 .4rem; animation: sava-up .6s var(--ease) both; }
.sava-hero-logo { width: 84px; height: 84px; margin: 0 auto 14px; border-radius: 24px;
  display: flex; align-items: center; justify-content: center; overflow: hidden;
  background: linear-gradient(145deg, rgba(var(--accent-rgb),.55), rgba(var(--accent-rgb),.15));
  border: 1px solid rgba(255,255,255,.18);
  box-shadow: 0 10px 40px rgba(var(--accent-rgb),.35); animation: sava-float 6s ease-in-out infinite; }
.sava-hero-logo img { width: 100%; height: 100%; object-fit: cover; }
.sava-hero-logo img.sava-bird { width: 62%; height: auto; object-fit: contain; }
.sava-hero h1 { font-size: 1.85rem; line-height: 1.15; margin: 0; padding: 0; font-weight: 800;
  background: linear-gradient(180deg, #fff 30%, #BFD4FF 100%); -webkit-background-clip: text;
  background-clip: text; -webkit-text-fill-color: transparent; }
.sava-hero p { margin: .5rem auto 0; color: var(--muted); max-width: 30ch; font-size: .98rem; }
.sava-eyebrow { display: inline-flex; align-items: center; gap: 8px; padding: 5px 14px;
  border-radius: 999px; border: 1px solid var(--line); background: var(--glass);
  color: #CBD5E1; font-size: .72rem; font-weight: 600; letter-spacing: .14em;
  text-transform: uppercase; margin-bottom: 12px; }
.sava-eyebrow::before { content: ""; width: 7px; height: 7px; border-radius: 50%;
  background: var(--ok); box-shadow: 0 0 0 0 rgba(34,197,94,.6); animation: sava-ping 2s infinite; }

/* ---------- steps / chips ---------- */
.sava-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 14px 0 18px; }
.sava-step { text-align: center; padding: 12px 6px; border-radius: 16px; border: 1px solid var(--line);
  background: var(--glass); color: #CBD5E1; font-size: .78rem; line-height: 1.25;
  animation: sava-up .6s var(--ease) both; animation-delay: calc(var(--d, 0) * 90ms + 120ms); }
.sava-step b { display: grid; place-items: center; width: 26px; height: 26px; margin: 0 auto 6px;
  border-radius: 50%; background: rgba(var(--accent-rgb),.22); color: #fff; font-size: .82rem; }
.sava-chip { display: inline-block; padding: 3px 11px; border-radius: 999px; font-size: .76rem;
  font-weight: 600; background: rgba(var(--accent-rgb),.18); border: 1px solid rgba(var(--accent-rgb),.4); }

/* ---------- glass panels / forms / expanders ---------- */
.sava-panel, [data-testid="stForm"], [data-testid="stExpander"] {
  background: var(--glass); border: 1px solid var(--line); border-radius: var(--radius);
  backdrop-filter: blur(10px); }
.sava-panel { padding: 18px; margin: 10px 0; animation: sava-up .5s var(--ease) both; }
[data-testid="stForm"] { padding: 18px 16px 14px; }
[data-testid="stExpander"] details { border: 0; }
[data-testid="stExpander"] summary { font-weight: 600; }
.sava-note, [data-testid="stMarkdownContainer"] p.sava-note { color: var(--muted); font-size: .82rem; margin: 0 0 6px; }
[data-testid="stForm"] [data-testid="stMarkdownContainer"] p { font-size: .92rem; }
.sava-h { font-size: 1.05rem; font-weight: 700; margin: 4px 0 2px; }

/* ---------- inputs / buttons ---------- */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input, textarea {
  border-radius: 14px; font-size: 1.05rem; min-height: 3rem;
  background: rgba(255,255,255,.06); border: 1px solid var(--line); }
[data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus {
  border-color: rgba(var(--accent-rgb),.9); box-shadow: 0 0 0 3px rgba(var(--accent-rgb),.28); }
[data-testid="stTextInput"] label p, [data-testid="stNumberInput"] label p { font-weight: 600; }
[data-testid^="stBaseButton"] { border-radius: 14px; min-height: 3rem; font-weight: 700;
  transition: transform .18s var(--ease), box-shadow .18s var(--ease), filter .18s; }
[data-testid^="stBaseButton"]:hover { transform: translateY(-1px); }
[data-testid^="stBaseButton"]:active { transform: translateY(1px) scale(.99); }
[data-testid^="stBaseButton-primary"] {
  background: linear-gradient(135deg, rgb(var(--accent-rgb)), color-mix(in srgb, rgb(var(--accent-rgb)) 62%, #000));
  color: var(--accent-ink); border: 0; box-shadow: 0 8px 26px rgba(var(--accent-rgb),.38); }
[data-testid^="stBaseButton-primary"]:hover { box-shadow: 0 12px 34px rgba(var(--accent-rgb),.5); }
[data-testid^="stBaseButton-secondary"] { background: var(--glass); border: 1px solid var(--line); }
[data-testid="stLinkButton"] a { border-radius: 14px; min-height: 3rem; font-weight: 700; }
a.sava-btn { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 3rem;
  padding: 0 18px; border-radius: 14px; font-weight: 700; text-decoration: none; color: #fff;
  transition: transform .18s var(--ease), filter .18s; }
a.sava-btn:hover { transform: translateY(-2px); filter: brightness(1.08); }
a.sava-btn.wa { background: #25D366; color: #052e16; }
a.sava-btn.ig { background: linear-gradient(45deg,#f09433,#e6683c 25%,#dc2743 50%,#cc2366 75%,#bc1888); }
a.sava-btn.ghost { background: var(--glass); border: 1px solid var(--line); }

/* ---------- tabs (Streamlit 1.68 uses react-aria: data-testid="stTab") ---------- */
[data-testid="stTabs"] [role="tablist"] { gap: 6px; flex-wrap: wrap; box-shadow: none;
  background: var(--glass); padding: 5px; border-radius: 16px; border: 1px solid var(--line); }
[data-testid="stTab"] { border-radius: 12px; padding: 9px 14px; height: auto; flex: 1 1 auto;
  justify-content: center; color: var(--muted); font-weight: 600; transition: background .2s, color .2s; }
[data-testid="stTab"] p { font-weight: 600; font-size: .92rem; margin: 0; }
[data-testid="stTab"][aria-selected="true"] { background: rgba(var(--accent-rgb),.9); color: var(--accent-ink); }
[data-testid="stTab"][aria-selected="true"] p { color: var(--accent-ink); }
.react-aria-SelectionIndicator, [data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }
[data-testid="stTabs"] [role="tabpanel"] { padding-top: 14px; }

/* ---------- rows that must stay on one line on phones (container key => .st-key-*) ---------- */
.st-key-staffnav [data-testid="stHorizontalBlock"], .st-key-sessionbar [data-testid="stHorizontalBlock"] {
  flex-wrap: nowrap; gap: 8px; }
.st-key-staffnav [data-testid="stColumn"], .st-key-sessionbar [data-testid="stColumn"] { min-width: 0; }
.st-key-staffnav [data-testid="stPageLink"], .st-key-staffnav [data-testid="stPageLink-NavLink"],
.st-key-staffnav [data-testid="stPageLink"] a { width: 100%; display: flex; }
.st-key-staffnav [data-testid="stPageLink"] a { padding: 9px 8px; justify-content: center; }
.st-key-staffnav [data-testid="stPageLink"] p { font-size: .8rem; white-space: nowrap; }

/* ---------- metrics / alerts / nav links ---------- */
[data-testid="stMetric"] { background: var(--glass); border: 1px solid var(--line);
  border-radius: 16px; padding: 14px 16px; }
[data-testid="stMetricValue"] { font-weight: 800; }
[data-testid="stAlert"] { border-radius: 16px; border: 1px solid var(--line); }
[data-testid="stPageLink"] a { border-radius: 14px; border: 1px solid var(--line);
  background: var(--glass); padding: 12px 14px; transition: transform .18s var(--ease), border-color .18s; }
[data-testid="stPageLink"] a:hover { transform: translateY(-2px); border-color: rgba(var(--accent-rgb),.7); }
[data-testid="stPageLink"] a[aria-current="page"] { background: rgba(var(--accent-rgb),.25);
  border-color: rgba(var(--accent-rgb),.7); }
[data-testid="stPageLink"] p { font-weight: 600; font-size: .9rem; }
[data-testid="stProgress"] > div > div > div > div { background: rgb(var(--accent-rgb)); }
[data-testid="stDataFrame"] { border-radius: 16px; overflow: hidden; }

/* ---------- loyalty card ---------- */
.sava-card { position: relative; overflow: hidden; border-radius: 26px; padding: 20px 18px 16px;
  margin: 10px 0 14px; color: #fff; border: 1px solid rgba(255,255,255,.16);
  background:
    radial-gradient(420px 220px at 100% 0%, rgba(var(--accent-rgb),.55), transparent 70%),
    linear-gradient(160deg, #13203A 0%, #0A1426 100%);
  box-shadow: 0 24px 60px rgba(0,0,0,.45), 0 0 0 1px rgba(var(--accent-rgb),.12) inset;
  animation: sava-up .7s var(--ease) both; }
.sava-card-shine { position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(115deg, transparent 35%, rgba(255,255,255,.12) 50%, transparent 65%);
  transform: translateX(-120%); animation: sava-shine 5.5s ease-in-out 1.2s infinite; }
.sava-card-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 14px; }
.sava-card-title { font-size: .72rem; letter-spacing: .16em; text-transform: uppercase;
  color: #CBD5E1; font-weight: 600; }
.sava-card-count { font-size: 1.5rem; font-weight: 800; }
.sava-stamps { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin: 6px 0 16px; }
.sava-stamp { width: var(--sz, 54px); height: var(--sz, 54px); border-radius: 50%; display: grid;
  place-items: center; font-weight: 800; font-size: calc(var(--sz, 54px) * .42); color: var(--accent-ink);
  border: 2px dashed rgba(255,255,255,.28); background: rgba(255,255,255,.04); }
.sava-stamp[data-state="filled"] { border: 0;
  background: radial-gradient(circle at 30% 25%, rgba(255,255,255,.55), transparent 45%), var(--accent);
  box-shadow: 0 6px 18px rgba(var(--accent-rgb),.55);
  animation: sava-pop .55s var(--ease) both; animation-delay: calc(var(--i) * 110ms + 250ms); }
.sava-stamp[data-next="1"] { border-color: rgba(var(--accent-rgb),1);
  animation: sava-ring 2s ease-in-out 1s infinite; }
.sava-meter { height: 8px; border-radius: 99px; background: rgba(255,255,255,.1); overflow: hidden; }
.sava-meter span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, rgba(var(--accent-rgb),.7), #fff);
  animation: sava-fill 1.1s var(--ease) .3s both; }
.sava-card-foot { display: flex; justify-content: space-between; align-items: center; gap: 10px;
  margin-top: 14px; font-size: .9rem; }
.sava-reward { font-weight: 700; color: #fff; }
.sava-card-holder { color: var(--muted); font-size: .8rem; }

/* ---------- reward banner + confetti ---------- */
.sava-banner { position: relative; overflow: hidden; text-align: center; border-radius: 20px;
  padding: 18px 14px; margin: 10px 0; font-weight: 800; font-size: 1.1rem; color: #3B2A00;
  background: linear-gradient(135deg, #FDE68A, #FBBF24 55%, #F59E0B);
  box-shadow: 0 14px 40px rgba(251,191,36,.35); animation: sava-pop .7s var(--ease) both; }
.sava-banner small { display: block; font-weight: 600; opacity: .8; margin-top: 4px; font-size: .84rem; }
.sava-confetti { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
.sava-confetti i { position: absolute; top: -12px; left: calc(var(--x) * 1%); width: 8px; height: 14px;
  border-radius: 2px; background: var(--c); opacity: 0; animation: sava-fall 2.6s ease-in calc(var(--x) * 18ms) 2; }

/* ---------- customer preview, results ---------- */
.sava-person { display: flex; align-items: center; gap: 14px; padding: 14px; margin: 8px 0 12px;
  border-radius: 18px; background: var(--glass); border: 1px solid var(--line);
  animation: sava-up .4s var(--ease) both; }
.sava-avatar { width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center;
  font-weight: 800; background: rgb(var(--accent-rgb)); color: var(--accent-ink); flex: none; }
.sava-person b { display: block; font-size: 1.05rem; }
.sava-person span { color: var(--muted); font-size: .88rem; }
.sava-person .sava-chip { margin-left: auto; white-space: nowrap; }
.sava-result { text-align: center; padding: 22px 14px 18px; border-radius: 22px; margin: 10px 0;
  border: 1px solid rgba(34,197,94,.4); background: linear-gradient(160deg, rgba(34,197,94,.18), rgba(34,197,94,.05));
  animation: sava-pop .6s var(--ease) both; }
.sava-result.bad { border-color: rgba(248,113,113,.45);
  background: linear-gradient(160deg, rgba(248,113,113,.18), rgba(248,113,113,.05)); }
.sava-result h3 { margin: 10px 0 4px; font-size: 1.35rem; }
.sava-result p { margin: 0; color: #CBD5E1; }
.sava-check { width: 64px; height: 64px; margin: 0 auto; }
.sava-check circle { fill: none; stroke: var(--ok); stroke-width: 4; stroke-dasharray: 190;
  stroke-dashoffset: 190; animation: sava-draw .7s var(--ease) forwards; }
.sava-check path { fill: none; stroke: var(--ok); stroke-width: 5; stroke-linecap: round;
  stroke-linejoin: round; stroke-dasharray: 50; stroke-dashoffset: 50; animation: sava-draw .5s var(--ease) .55s forwards; }
.sava-result.bad .sava-check circle, .sava-result.bad .sava-check path { stroke: var(--bad); }

/* ---------- one-time code ---------- */
.sava-code-wrap { text-align: center; padding: 22px 12px 18px; border-radius: 24px; margin: 10px 0;
  border: 1px solid rgba(var(--accent-rgb),.5);
  background: radial-gradient(360px 160px at 50% 0%, rgba(var(--accent-rgb),.35), transparent 70%), var(--surface);
  animation: sava-pop .5s var(--ease) both; }
.sava-code-label { color: var(--muted); font-size: .8rem; letter-spacing: .14em; text-transform: uppercase; }
.sava-code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 3.6rem;
  font-weight: 800; letter-spacing: .16em; padding-left: .16em; line-height: 1.15; margin: 6px 0 12px;
  background: linear-gradient(180deg, #fff, #93C5FD); -webkit-background-clip: text; background-clip: text;
  -webkit-text-fill-color: transparent; }
.sava-ttl { height: 8px; border-radius: 99px; background: rgba(255,255,255,.1); overflow: hidden; }
.sava-ttl span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, var(--ok), #86EFAC); transition: width 1s linear; }
.sava-ttl.low span { background: linear-gradient(90deg, #F59E0B, #F87171); }
.sava-ttl-text { margin-top: 8px; color: #CBD5E1; font-size: .9rem; font-variant-numeric: tabular-nums; }

/* ---------- admin: checklist, KPIs, QR ---------- */
.sava-checklist { display: grid; gap: 8px; margin: 10px 0 16px; }
.sava-check-item { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 16px;
  border: 1px solid var(--line); background: var(--glass); }
.sava-check-item i { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
  font-style: normal; font-weight: 800; font-size: .85rem; background: rgba(148,163,184,.2); flex: none; }
.sava-check-item.done i { background: var(--ok); color: #052e16; }
.sava-check-item.todo { border-color: rgba(var(--accent-rgb),.6); }
.sava-check-item span { color: var(--muted); font-size: .85rem; display: block; }
.sava-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 6px 0 12px; }
.sava-kpi { padding: 16px; border-radius: 18px; border: 1px solid var(--line); background: var(--glass);
  animation: sava-up .5s var(--ease) both; animation-delay: calc(var(--d, 0) * 80ms); }
.sava-kpi b { display: block; font-size: 1.9rem; font-weight: 800; line-height: 1.1; }
.sava-kpi span { color: var(--muted); font-size: .82rem; }
.sava-qr { background: #fff; border-radius: 18px; padding: 12px; width: min(260px, 100%); margin: 8px auto;
  box-shadow: 0 16px 40px rgba(0,0,0,.4); }
.sava-qr svg { width: 100%; height: auto; display: block; }
.sava-link { word-break: break-all; font-size: .85rem; color: #93C5FD; text-align: center; }

/* ---------- footer ---------- */
.sava-footer { margin-top: 38px; padding-top: 22px; text-align: center; border-top: 1px solid var(--line);
  animation: sava-up .6s var(--ease) both; }
.sava-footer img.sava-wordmark { height: 34px; width: auto; opacity: .95; }
.sava-footer-by { color: var(--muted); font-size: .82rem; margin-top: 8px; }
.sava-footer-lema { color: #CBD5E1; font-size: .9rem; margin: 10px auto 14px; max-width: 34ch; }
.sava-footer-links { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; max-width: 360px; margin: 0 auto; }
.sava-footer-links a.sava-btn { min-height: 2.6rem; font-size: .88rem; }

/* ---------- keyframes ---------- */
@keyframes sava-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes sava-up { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
@keyframes sava-pop { 0% { opacity: 0; transform: scale(.6); } 70% { transform: scale(1.08); }
  100% { opacity: 1; transform: scale(1); } }
@keyframes sava-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
@keyframes sava-ping { 70% { box-shadow: 0 0 0 9px rgba(34,197,94,0); } 100% { box-shadow: 0 0 0 0 rgba(34,197,94,0); } }
@keyframes sava-ring { 0%,100% { box-shadow: 0 0 0 0 rgba(var(--accent-rgb),.55); }
  50% { box-shadow: 0 0 0 9px rgba(var(--accent-rgb),0); } }
@keyframes sava-shine { 0%,55% { transform: translateX(-120%); } 100% { transform: translateX(120%); } }
@keyframes sava-fill { from { width: 0; } to { width: var(--pct); } }
@keyframes sava-draw { to { stroke-dashoffset: 0; } }
@keyframes sava-fall { 0% { opacity: 1; transform: translateY(0) rotate(0); }
  100% { opacity: 0; transform: translateY(230px) rotate(540deg); } }

@media (max-width: 420px) {
  .sava-kpi:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .sava-code { font-size: 2.8rem; }
  .sava-hero h1 { font-size: 1.6rem; }
  [data-testid="stMainBlockContainer"] { padding-left: .9rem; padding-right: .9rem; }
}
@media (min-width: 900px) {
  [data-testid="stMainBlockContainer"] { max-width: 620px; }
  [data-testid="stApp"]:has(.sava-wide) [data-testid="stMainBlockContainer"] { max-width: 980px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .001ms !important; animation-iteration-count: 1 !important;
    animation-delay: 0ms !important; transition-duration: .001ms !important; }
  .sava-confetti { display: none; }
}
</style>
"""

_HIDE_SIDEBAR = """
<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] { display: none; }
</style>
"""


def css(accent: str = ACCENT, *, hide_sidebar: bool = False) -> str:
    """Full style block for a page. ``accent`` tints the card and primary actions."""
    color = safe_color(accent, ACCENT)
    r, g, b = rgb_triplet(color)
    block = (
        _BASE.replace("__ACCENT_RGB__", f"{r}, {g}, {b}")
        .replace("__ACCENT_INK__", ink_for(color))
        .replace("__ACCENT__", color)
    )
    return block + (_HIDE_SIDEBAR if hide_sidebar else "")
