"""Single source of visual identity: SAVA light design system + per-business accent.

Brand values follow the SAVA website (sava-web/assets/style.css): Inter, graphite
#0D1117/#1E232B from the logo, white, and one SAVA blue, #1D4ED8 (same as SAVA's payment page). White canvas, graphite text and
SAVA blue actions, white cards with soft shadows. The business
color fills the whole page of a client (``_CLIENT``): SAVA only signs the footer card.
Two layouts from one stylesheet: a fuller, multi-column view on computers and a compact,
single-column view on phones (Streamlit stacks ``st.columns`` under 640 px).

Only native selectors (data-testid / semantic tags / our own classes); never ``.st-emotion-cache-*``.
All animation is CSS-only and switched off under ``prefers-reduced-motion``.
"""

from __future__ import annotations

import base64

from sava_loyalty.colors import ink_for, on_dark, relative_luminance, rgb_triplet, safe_color
from ui.style_frasco import FRASCO

BG = "#FFFFFF"
SURFACE = "#F6F8FB"
NAVY = "#0D1117"
ACCENT = "#1D4ED8"
TEXT = "#0F172A"
MUTED = "#475569"
SUCCESS = "#16A34A"
GOLD = "#F59E0B"
GREEN = "#22C55E"  # SAVA's accent on graphite

# A business color lighter than this would vanish on the white page (e.g. #FFFFFF): fall back
# to SAVA blue for buttons and stamps.
MAX_ACCENT_LUMINANCE = 0.6


def _mask(body: str) -> str:
    """Line icon as a CSS mask: it takes the color of the button's text."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#000' "
        f"stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>{body}</svg>"
    )
    return f"url(data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()})"


WA_ICON = _mask(
    "<path d='M3 21l1.7-5A8.5 8.5 0 1 1 8 19.3L3 21z'/><path d='M9 10c0 3 2 5 5 5l1.3-1.3-2-1-1 "
    ".8c-1-.4-1.8-1.2-2.2-2.2l.8-1-1-2L9 10z'/>"
)
IG_ICON = _mask(
    "<rect x='3' y='3' width='18' height='18' rx='5'/><circle cx='12' cy='12' r='4'/>"
    "<circle cx='17.5' cy='6.5' r='1' fill='#000'/>"
)

_BASE = """
<style>
/* Inter ships with the app (static/, OFL): no third-party request holds back the first paint */
@font-face { font-family: 'Inter'; font-style: normal; font-weight: 100 900; font-display: swap;
  src: url('app/static/inter-latin.woff2') format('woff2'); }
:root {
  --bg: #FFFFFF; --soft: #F6F8FB; --text: #0F172A; --muted: #475569; --navy: #0D1117;
  --graphite: #1E232B; --blue-d: #1E40AF; --blue-l: #F1F4F9; --blue-s: #22C55E;
  --line: #E2E8F0; --line-strong: #CBD5E1; --sava: #1D4ED8;
  --accent: __ACCENT__; --accent-rgb: __ACCENT_RGB__; --accent-ink: __ACCENT_INK__;
  --accent-dark: __ACCENT_DARK__;
  --ok: #16A34A; --gold: #F59E0B; --bad: #DC2626;
  --radius: 18px; --ease: cubic-bezier(.22,1,.36,1);
  --shadow: 0 1px 2px rgba(15,23,42,.04), 0 6px 22px rgba(15,23,42,.06);
  --font: 'Inter', system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-head: var(--font);
}

/* ---------- page canvas (white, no dark mode) ---------- */
html { font-size: 17.5px; }
[data-testid="stApp"] {
  background:
    radial-gradient(1100px 360px at 50% -140px, rgba(29,78,216,.10), transparent 70%),
    var(--bg);
  color: var(--text); font-family: var(--font);
}
[data-testid="stAppViewContainer"],
[data-testid="stApp"] :is(p, label, li, div, span, input, textarea, button, a, b, strong, small, h4, h5, h6):not(
  [data-testid="stIconMaterial"]) { font-family: var(--font); }
[data-testid="stApp"] h1, [data-testid="stApp"] h2, [data-testid="stApp"] h3 {
  font-family: var(--font-head); color: var(--navy); font-weight: 800; letter-spacing: -.03em; }
/* Hide every piece of Streamlit's own chrome so customers only see SAVA */
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stToolbarActions"],
[data-testid="stMainMenu"], #MainMenu, [data-testid="stAppDeployButton"],
[data-testid="stStatusWidget"], [data-testid="stDecoration"], [class*="viewerBadge"],
footer { display: none !important; visibility: hidden !important; }
/* Zoomed out ~15% so nothing feels cramped; 17.5px x .85 = 14.9px body text on screen */
[data-testid="stMainBlockContainer"] {
  zoom: .85; max-width: 1320px; padding: 1rem 2rem 3rem; animation: sava-fade .45s var(--ease) both; }
[data-testid="stSidebarNav"] { display: none; }
a { color: var(--sava); }

/* ---------- SAVA top bar ---------- */
.sava-topbar { display: flex; align-items: center; gap: 14px; padding: 10px 4px 14px;
  margin-bottom: 6px; border-bottom: 1px solid var(--line); }
.sava-topbar img { height: 30px; width: auto; display: block; }
.sava-topbar-sep { width: 1px; height: 22px; background: var(--line-strong); }
.sava-topbar-title { font-family: var(--font-head); font-weight: 700; color: var(--navy);
  font-size: 1rem; letter-spacing: -.01em; }
.sava-topbar-pill { margin-left: auto; display: inline-flex; align-items: center; gap: 8px;
  padding: 6px 12px; border-radius: 999px; background: var(--soft); border: 1px solid #D5DCE8;
  color: #1D4ED8; font-size: .86rem; font-weight: 600; white-space: nowrap; }
.sava-topbar-pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%;
  background: var(--ok); animation: sava-ping 2s infinite; }

/* ---------- business header for staff ---------- */
.sava-clientbar { display: flex; align-items: center; justify-content: center; gap: 18px; padding: 16px 20px;
  margin: 6px 0 14px; border-radius: 22px; color: #fff; background: linear-gradient(160deg, #0D1117, #1E232B); }
.sava-clientbar img, .sava-clientbar i { flex: none; width: 78px; height: 78px; border-radius: 50%; object-fit: cover;
  border: 2px solid rgb(var(--accent-rgb)); }
.sava-clientbar i { display: grid; place-items: center; background: #fff; color: var(--navy); font: 800 1.6rem/1 var(--font-head); }
.sava-clientbar b { display: block; font-size: 1.55rem; font-weight: 800; line-height: 1.15; color: #fff; }
.sava-clientbar span { font-size: 1rem; font-weight: 600; color: #E2E8F0; }
.sava-card-logo { width: 46px; height: 46px; border-radius: 50%; object-fit: cover; vertical-align: middle;
  border: 2px solid rgb(var(--accent-rgb)); }
.sava-hero-logo i { font: 800 2.2rem/1 var(--font-head); color: var(--navy); }

/* ---------- hero (computer: horizontal banner / phone: centered and compact) ---------- */
.sava-hero { position: relative; overflow: hidden; display: grid; grid-template-columns: 1fr;
  justify-items: center; align-items: center; gap: 14px; text-align: center; padding: 30px 30px 32px;
  margin: 10px 0 18px;
  border-radius: 24px; border: 0; color: #fff; box-shadow: 0 20px 48px rgba(13,17,23,.22);
  background:
    radial-gradient(620px 300px at 88% -20%, rgba(29,78,216,.45), transparent 62%),
    radial-gradient(380px 220px at 0% 120%, rgba(29,78,216,.18), transparent 70%),
    linear-gradient(160deg, #0D1117 0%, #1E232B 100%);
  animation: sava-up .55s var(--ease) both; }
.sava-hero::after { content: ""; position: absolute; right: -60px; top: -60px; width: 220px; height: 220px;
  border-radius: 50%; border: 28px solid rgba(255,255,255,.07); pointer-events: none; }
.sava-hero-logo { width: 96px; height: 96px; border-radius: 26px; display: flex;
  align-items: center; justify-content: center; overflow: hidden; background: #fff;
  box-shadow: 0 12px 30px rgba(0,0,0,.25); animation: sava-float 4s ease-in-out infinite; }
.sava-hero-logo img { width: 100%; height: 100%; object-fit: cover; }
.sava-hero-logo:not(.sava-bird-wrap) { border: 1px solid rgba(255,255,255,.22); }
.sava-hero-logo.sava-bird-wrap { background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.3); }
.sava-hero-logo img.sava-bird { width: 62%; height: auto; object-fit: contain; }
.sava-hero h1 { font-family: var(--font-head); font-size: 2.15rem; line-height: 1.12; margin: 0;
  padding: 0; font-weight: 800; color: #fff; }
.sava-hero p { margin: .45rem 0 0; color: #CBD5E1; font-size: 1.1rem; line-height: 1.6; }
.sava-hero .sava-eyebrow { background: rgba(29,78,216,.14); border-color: rgba(255,255,255,.3); color: #E2E8F0; }
.sava-eyebrow { display: inline-flex; align-items: center; gap: 8px; padding: 4px 12px;
  border-radius: 999px; background: #fff; border: 1px solid #D5DCE8; color: #1D4ED8;
  font-size: .8rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase;
  margin-bottom: 8px; }

/* ---------- section titles, panels, notes ---------- */
.sava-h { font-family: var(--font-head); font-size: 1.05rem; font-weight: 700; color: var(--navy);
  margin: 2px 0 4px; }
.sava-section { display: flex; align-items: center; justify-content: center; gap: 10px; margin: 18px 0 10px;
  font-family: var(--font-head); font-weight: 700; color: var(--navy); font-size: 1.05rem; }
.sava-section::before, .sava-section::after { content: ""; width: 28px; height: 3px; border-radius: 3px;
  background: var(--sava); }
.sava-panel, [data-testid="stForm"], [data-testid="stExpander"] {
  background: #fff; border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow); }
.sava-panel { padding: 18px 20px; margin: 10px 0; color: var(--text); animation: sava-up .45s var(--ease) both; }
.sava-panel.soft { background: var(--soft); border-color: #D5DCE8; box-shadow: none; }
[data-testid="stForm"] { padding: 18px 18px 14px; }
[data-testid="stExpander"] details { border: 0; }
[data-testid="stExpander"] summary { font-weight: 600; color: var(--navy); }
.sava-note, [data-testid="stMarkdownContainer"] p.sava-note { color: var(--muted); font-size: .92rem; margin: 0 0 6px; }

/* ---------- steps, chips, facts ---------- */
.sava-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 12px 0 16px; }
.sava-step { text-align: center; padding: 14px 8px; border-radius: 16px; border: 1px solid var(--line);
  background: #fff; box-shadow: var(--shadow); color: var(--text); font-size: .92rem; line-height: 1.3;
  font-weight: 500; animation: sava-up .5s var(--ease) both; animation-delay: calc(var(--d, 0) * 80ms + 100ms); }
.sava-step b { display: grid; place-items: center; width: 28px; height: 28px; margin: 0 auto 8px;
  border-radius: 50%; background: var(--sava); color: #fff; font-size: .92rem; }
.sava-chip { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .84rem;
  font-weight: 700; color: #1D4ED8; background: #F1F4F9; border: 1px solid #CBD5E1; }
.sava-facts { display: grid; gap: 8px; margin: 8px 0 4px; }
.sava-fact { display: flex; justify-content: space-between; gap: 12px; padding: 10px 12px;
  border-radius: 12px; background: var(--soft); font-size: .9rem; }
.sava-fact span { color: var(--muted); }
.sava-fact b { color: var(--navy); text-align: right; }

/* ---------- inputs / buttons ---------- */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input, textarea {
  font-size: 19px; min-height: 2.9rem; color: var(--text); } /* 19px x .85 = 16.2px: no iOS auto-zoom */
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"] {
  border-radius: 12px; background: #F8FAFC; border-color: #D6DEEA; }
[data-testid="stTextInputRootElement"]:focus-within,
[data-testid="stNumberInputContainer"]:focus-within {
  border-color: rgb(var(--accent-rgb)); box-shadow: 0 0 0 3px rgba(var(--accent-rgb),.18); background: #fff; }
[data-testid="stTextInput"] label p, [data-testid="stNumberInput"] label p { font-weight: 600; color: var(--navy); }
[data-testid^="stBaseButton"] { border-radius: 10px; min-height: 3rem; font-weight: 700; font-size: 1rem;
  transition: transform .18s var(--ease), box-shadow .18s var(--ease), filter .18s; }
[data-testid^="stBaseButton"]:hover { transform: translateY(-1px); }
[data-testid^="stBaseButton"]:active { transform: translateY(1px) scale(.99); }
[data-testid^="stBaseButton-primary"] {
  background: rgb(var(--accent-rgb));
  color: var(--accent-ink); border: 0; box-shadow: 0 10px 24px rgba(var(--accent-rgb),.28); }
[data-testid^="stBaseButton-primary"] p { color: var(--accent-ink); }
[data-testid^="stBaseButton-primary"]:hover { transform: translateY(-2px);
  background: color-mix(in srgb, rgb(var(--accent-rgb)) 84%, #0D1117);
  box-shadow: 0 14px 30px rgba(var(--accent-rgb),.36); color: var(--accent-ink); }
[data-testid^="stBaseButton-secondary"] { background: #fff; border: 1px solid var(--line-strong); color: var(--navy); }
[data-testid^="stBaseButton-secondary"]:hover { border-color: rgb(var(--accent-rgb)); color: rgb(var(--accent-rgb)); }
[data-testid="stLinkButton"] a { border-radius: 12px; min-height: 3rem; font-weight: 700; }
a.sava-btn { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 2.9rem;
  padding: 0 18px; border-radius: 12px; font-weight: 700; text-decoration: none; color: #fff;
  transition: transform .18s var(--ease), filter .18s; }
a.sava-btn:hover { transform: translateY(-2px); filter: brightness(1.05); }
a.sava-btn.wa { background: #25D366; color: #052E16; }
a.sava-btn.ig { background: linear-gradient(45deg,#f09433,#e6683c 25%,#dc2743 50%,#cc2366 75%,#bc1888); color: #fff; }
a.sava-btn.web { background: var(--navy); color: #fff; }
a.sava-btn.ghost { background: #fff; border: 1px solid var(--line-strong); color: var(--navy); }

/* ---------- tabs (Streamlit 1.68 uses react-aria: data-testid="stTab") ---------- */
[data-testid="stTabs"] [role="tablist"] { gap: 6px; flex-wrap: wrap; box-shadow: none;
  background: #F1F5F9; padding: 5px; border-radius: 14px; border: 1px solid var(--line); }
[data-testid="stTab"] { border-radius: 10px; padding: 9px 16px; height: auto; flex: 1 1 auto;
  justify-content: center; color: var(--muted); font-weight: 600; transition: background .2s, color .2s; }
[data-testid="stTab"] p { font-weight: 600; font-size: .92rem; margin: 0; }
[data-testid="stTab"]:hover { color: var(--navy); background: rgba(255,255,255,.7); }
[data-testid="stTab"][aria-selected="true"] { background: #fff; color: var(--navy);
  box-shadow: 0 1px 2px rgba(15,23,42,.08), 0 4px 12px rgba(15,23,42,.06); }
[data-testid="stTab"][aria-selected="true"] p { color: var(--navy); }
.react-aria-SelectionIndicator, [data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }
[data-testid="stTabs"] [role="tabpanel"] { padding-top: 14px; }

/* ---------- rows that must stay on one line on phones (container key => .st-key-*) ---------- */
/* Invisible holder of the staff-session cookie script */
.st-key-sava_cookie { display: none !important; }
/* One-screen selector: Cliente · Mostrador · Administración */
.st-key-viewswitch { max-width: 680px; margin: 2px auto 14px; }
.st-key-viewswitch [data-testid="stButtonGroup"] { width: 100%; }
.st-key-viewswitch button { flex: 1 1 0; min-height: 2.8rem; font-weight: 700; border-radius: 12px; }
.st-key-viewswitch button[aria-checked="true"] {
  background: var(--accent); border-color: var(--accent); color: #fff; }
.st-key-viewswitch button[aria-checked="true"] p { color: #fff; }
.st-key-staffnav [data-testid="stHorizontalBlock"], .st-key-sessionbar [data-testid="stHorizontalBlock"] {
  flex-wrap: nowrap; gap: 8px; }
.st-key-staffnav [data-testid="stColumn"], .st-key-sessionbar [data-testid="stColumn"] { min-width: 0; }
.st-key-staffnav [data-testid="stPageLink"], .st-key-staffnav [data-testid="stPageLink-NavLink"],
.st-key-staffnav [data-testid="stPageLink"] a { width: 100%; display: flex; }
.st-key-staffnav [data-testid="stPageLink"] a { padding: 9px 8px; justify-content: center; }
.st-key-staffnav [data-testid="stPageLink"] p { font-size: .92rem; white-space: nowrap; }

/* ---------- metrics / alerts / nav links / tables ---------- */
[data-testid="stMetric"] { background: #fff; border: 1px solid var(--line); border-radius: 16px;
  padding: 14px 16px; box-shadow: var(--shadow); }
[data-testid="stMetricValue"] { font-weight: 800; color: var(--navy); }
[data-testid="stAlert"] { border-radius: 14px; }
[data-testid="stPageLink"] a { border-radius: 12px; border: 1px solid var(--line); background: #fff;
  padding: 11px 14px; box-shadow: var(--shadow); transition: transform .18s var(--ease), border-color .18s; }
[data-testid="stPageLink"] a:hover { transform: translateY(-2px); border-color: rgb(var(--accent-rgb)); }
[data-testid="stPageLink"] a[aria-current="page"] { background: #F1F4F9; border-color: rgb(var(--accent-rgb)); }
[data-testid="stPageLink"] p { font-weight: 600; font-size: .9rem; color: var(--navy); }
[data-testid="stProgress"] > div > div > div > div { background: rgb(var(--accent-rgb)); }
[data-testid="stDataFrame"] { border-radius: 14px; overflow: hidden; border: 1px solid var(--line); }

/* ---------- loyalty card (SAVA blue card, business-colored stamps) ---------- */
.sava-card { position: relative; overflow: hidden; border-radius: 24px; padding: 20px 20px 16px;
  margin: 10px 0 14px; color: #fff; border: 1px solid rgba(255,255,255,.12);
  background:
    radial-gradient(420px 220px at 100% 0%, rgba(var(--accent-rgb),.55), transparent 70%),
    linear-gradient(155deg, #1E232B 0%, #0D1117 100%);
  box-shadow: 0 22px 50px rgba(13,17,23,.25); animation: sava-up .6s var(--ease) both; }
.sava-card-shine { position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(115deg, transparent 35%, rgba(255,255,255,.14) 50%, transparent 65%);
  transform: translateX(-120%); animation: sava-shine 5.5s ease-in-out 1.2s infinite; }
.sava-card-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 14px; }
.sava-card-title { font-size: .8rem; letter-spacing: .16em; text-transform: uppercase;
  color: #E2E8F0; font-weight: 700; }
.sava-card-count { font-family: var(--font-head); font-size: 1.5rem; font-weight: 800; color: #fff; }
.sava-stamps { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin: 6px 0 16px; }
.sava-stamp { width: var(--sz, 54px); height: var(--sz, 54px); border-radius: 50%; display: grid;
  place-items: center; font-weight: 800; font-size: calc(var(--sz, 54px) * .42); color: var(--accent-ink);
  border: 2px dashed rgba(255,255,255,.4); background: rgba(255,255,255,.07); }
.sava-stamp[data-state="filled"] { border: 2px solid rgba(255,255,255,.9);
  background: radial-gradient(circle at 30% 25%, rgba(255,255,255,.5), transparent 45%), var(--accent);
  box-shadow: 0 6px 18px rgba(0,0,0,.25);
  animation: sava-pop .55s var(--ease) both; animation-delay: calc(var(--i) * 110ms + 250ms); }
.sava-stamp[data-next="1"] { border-color: #fff; animation: sava-ring 2s ease-in-out 1s infinite; }
.sava-meter { height: 8px; border-radius: 99px; background: rgba(255,255,255,.18); overflow: hidden; }
.sava-meter span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, #22C55E, #fff); animation: sava-fill 1.1s var(--ease) .3s both; }
.sava-card-foot { display: flex; justify-content: space-between; align-items: center; gap: 10px;
  margin-top: 14px; font-size: .92rem; }
.sava-reward { font-weight: 700; color: #fff; }
.sava-card-sign { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
.sava-stamp[data-state="empty"] { color: rgba(255,255,255,.55); font-size: .92rem; font-weight: 700; }
.sava-stamp[data-state="partial"] { border: 2px solid rgba(255,255,255,.9); color: #fff;
  font-size: .92rem; font-weight: 800; text-shadow: 0 1px 2px rgba(0,0,0,.45);
  background: conic-gradient(var(--accent) var(--fill, 0%), rgba(255,255,255,.1) 0); }
.sava-card-note { text-align: center; color: #E2E8F0; font-size: .88rem; margin: -6px 0 12px; }
/* comfortable tap targets on any screen */
[data-testid="stCheckbox"] label, [data-testid="stRadio"] label { min-height: 44px; align-items: center; }
[data-testid="stExpander"] summary { min-height: 48px; }
[data-testid="stPageLink"] a { min-height: 44px; }
[data-testid="stTab"] { min-height: 44px; }
.sava-card-holder { color: #E2E8F0; font-size: .9rem; }
/* customer quick actions and guide */
.sava-quick { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin: 4px 0 12px; }
.sava-qa { display: flex; align-items: center; gap: 12px; min-height: 68px; padding: 12px 14px; border-radius: 18px;
  text-decoration: none !important; color: var(--navy) !important; background: #fff;
  border: 1.5px solid rgba(var(--accent-rgb),.35); box-shadow: 0 8px 20px rgba(13,17,23,.08);
  transition: transform .2s, box-shadow .2s, border-color .2s; }
.sava-qa:hover, .sava-qa:focus-visible { transform: translateY(-2px); border-color: rgb(var(--accent-rgb));
  box-shadow: 0 12px 26px rgba(var(--accent-rgb),.25); }
.sava-qa:active { transform: scale(.97); }
.sava-qa i { flex: none; display: grid; place-items: center; width: 44px; height: 44px; border-radius: 13px;
  background: rgb(var(--accent-rgb)); color: var(--accent-ink); }
.sava-qa[data-k="whatsapp"] i { background: #25D366; color: #05260F; }
.sava-qa svg { width: 22px; height: 22px; }
.sava-qa b { display: block; font-size: 1rem; line-height: 1.15; }
.sava-qa small { display: block; margin-top: 2px; font-size: .8rem; color: #64748B; }
.sava-bullets { margin: 6px 0 4px; padding: 0; list-style: none; display: grid; gap: 8px; }
.sava-bullets li { position: relative; padding-left: 26px; line-height: 1.45; }
.sava-bullets li:before { content: "✓"; position: absolute; left: 0; top: 0; width: 18px; height: 18px; border-radius: 50%;
  display: grid; place-items: center; font-size: .7rem; font-weight: 800; color: var(--accent-ink);
  background: rgb(var(--accent-rgb)); }
@media (prefers-reduced-motion: reduce) { .sava-qa { transition: none; } }
/* customer portal: in-page tiles, the three steps, the next reward, prizes and questions */
.sava-qa { animation: sava-up .45s var(--ease) both; }
.sava-qa[data-in="1"] i { background: linear-gradient(160deg, #1E232B, #0D1117); color: #fff; }
.sava-qa[data-k="tarjeta"] { border-color: rgb(var(--accent-rgb)); }
.sava-anchor { display: block; height: 0; scroll-margin-top: 14px; }
@media (prefers-reduced-motion: no-preference) {
  html, [data-testid="stMain"], [data-testid="stAppViewContainer"] { scroll-behavior: smooth; } }
.sava-flow { background: #fff; border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow);
  padding: 16px 14px 14px; margin: 6px 0 14px; animation: sava-up .5s var(--ease) both; }
.sava-flow-bar { height: 8px; border-radius: 99px; background: #E2E8F0; overflow: hidden; margin: 0 6px 14px; }
.sava-flow-bar span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, var(--ok), #22C55E); animation: sava-fill 1s var(--ease) .2s both; }
.sava-flow-steps { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.sava-flow-step { text-align: center; padding: 10px 6px; border-radius: 14px; border: 1.5px solid var(--line);
  background: var(--soft); transition: background .3s, border-color .3s;
  animation: sava-up .45s var(--ease) both; animation-delay: calc(var(--d, 0) * 90ms + 120ms); }
.sava-flow-step i { display: grid; place-items: center; width: 44px; height: 44px; margin: 0 auto 8px; border-radius: 50%;
  font-style: normal; font-weight: 800; font-size: 1.05rem; color: var(--navy); background: #fff;
  border: 2px solid var(--line-strong); }
.sava-flow-step b { display: block; font-size: .95rem; line-height: 1.2; color: var(--navy); }
.sava-flow-step small { display: block; margin-top: 4px; font-size: .8rem; line-height: 1.35; color: var(--muted); }
.sava-flow-step[data-state="done"] { background: #F0FDF4; border-color: #86EFAC; }
.sava-flow-step[data-state="done"] i { background: var(--ok); border-color: var(--ok); color: #fff;
  animation: sava-pop .45s var(--ease) both; }
.sava-flow-step[data-state="now"] { background: #fff; border-color: rgb(var(--accent-rgb)); }
.sava-flow-step[data-state="now"] i { background: rgb(var(--accent-rgb)); border-color: rgb(var(--accent-rgb));
  color: var(--accent-ink); animation: sava-breathe 2.6s ease-in-out 1s 3; }
.sava-nudge { position: relative; overflow: hidden; text-align: center; padding: 16px 18px 14px; margin: 4px 0 12px;
  border-radius: 20px; background: #fff; border: 2px solid rgb(var(--accent-rgb));
  box-shadow: 0 12px 28px rgba(var(--accent-rgb),.18); animation: sava-up .45s var(--ease) both; }
.sava-nudge-hi { display: block; font-size: .9rem; font-weight: 600; color: var(--muted); }
.sava-nudge b { display: block; margin: 4px 0 10px; font-family: var(--font-head); font-size: 1.6rem; line-height: 1.15;
  font-weight: 800; color: var(--navy); letter-spacing: -.02em; }
.sava-nudge-bar { height: 12px; border-radius: 99px; background: #E2E8F0; overflow: hidden; }
.sava-nudge-bar span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, rgb(var(--accent-rgb)), var(--ok)); animation: sava-fill 1.1s var(--ease) .25s both; }
.sava-nudge small { display: block; margin-top: 8px; font-size: .95rem; color: var(--text); }
.sava-prizes { display: grid; gap: 10px; margin: 6px 0 14px; }
.sava-prize { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 16px; background: #fff;
  border: 1px solid var(--line); box-shadow: var(--shadow); text-align: left;
  animation: sava-up .45s var(--ease) both; animation-delay: calc(var(--d, 0) * 80ms); }
.sava-prize > i { flex: none; display: grid; place-items: center; width: 44px; height: 44px; border-radius: 13px;
  font-style: normal; font-size: 1.3rem; background: linear-gradient(160deg, #1E232B, #0D1117); }
.sava-prize > div { flex: 1 1 auto; min-width: 0; }
.sava-prize b { display: block; color: var(--navy); line-height: 1.2; }
.sava-prize small { display: block; color: var(--muted); font-size: .85rem; }
.sava-prize-bar { height: 6px; border-radius: 99px; background: #E2E8F0; overflow: hidden; margin-top: 6px; }
.sava-prize-bar span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: rgb(var(--accent-rgb)); animation: sava-fill 1s var(--ease) .2s both; }
.sava-prize-status { flex: none; padding: 4px 10px; border-radius: 999px; font-size: .78rem; font-weight: 700;
  color: var(--navy); background: var(--soft); border: 1px solid var(--line); white-space: nowrap; }
.sava-prize[data-ready="1"] { border-color: #86EFAC; background: #F0FDF4; }
.sava-prize[data-ready="1"] .sava-prize-status { color: #fff; background: var(--ok); border-color: var(--ok); }
.sava-prize[data-ready="1"] .sava-prize-bar span { background: var(--ok); }
p.sava-faq-a, [data-testid="stMarkdownContainer"] p.sava-faq-a { margin: 0; line-height: 1.5; color: var(--text); text-align: left; }
/* points card: one bar per reward tier */
.sava-points { font-family: var(--font-head); font-size: 2.4rem; font-weight: 800; color: #fff;
  text-align: center; line-height: 1; margin: 4px 0 2px; }
.sava-points small { display: block; font-size: .8rem; letter-spacing: .14em; text-transform: uppercase;
  color: #E2E8F0; font-weight: 700; margin-top: 6px; }
.sava-tiers { display: grid; gap: 12px; margin: 16px 0 4px; }
.sava-tier-row { display: flex; justify-content: space-between; gap: 10px; font-size: .92rem;
  margin-bottom: 6px; color: #fff; }
.sava-tier-row b { font-weight: 700; }
.sava-tier-row span { color: #E2E8F0; white-space: nowrap; }
.sava-tier[data-ready="1"] .sava-tier-row span { color: #86EFAC; font-weight: 700; }

/* ---------- reward banner + confetti ---------- */
.sava-banner { position: relative; overflow: hidden; text-align: center; border-radius: 18px;
  padding: 18px 14px; margin: 10px 0; font-weight: 800; font-size: 1.1rem; color: #3B2A00;
  background: linear-gradient(135deg, #FEF3C7, #FCD34D 55%, #F59E0B);
  box-shadow: 0 12px 30px rgba(245,158,11,.25); animation: sava-pop .7s var(--ease) both; }
.sava-banner small { display: block; font-weight: 600; opacity: .85; margin-top: 4px; font-size: .92rem; }
.sava-confetti { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
.sava-confetti i { position: absolute; top: -12px; left: calc(var(--x) * 1%); width: 8px; height: 14px;
  border-radius: 2px; background: var(--c); opacity: 0; animation: sava-fall 2.6s ease-in calc(var(--x) * 18ms) 2; }

/* ---------- customer preview, results ---------- */
.sava-person { display: flex; align-items: center; gap: 14px; padding: 14px; margin: 8px 0 12px;
  border-radius: 16px; background: #fff; border: 1px solid var(--line); box-shadow: var(--shadow);
  animation: sava-up .4s var(--ease) both; }
.sava-avatar { width: 46px; height: 46px; border-radius: 50%; display: grid; place-items: center;
  font-weight: 800; background: rgb(var(--accent-rgb)); color: var(--accent-ink); flex: none; overflow: hidden; }
.sava-person b { display: block; font-size: 1.04rem; color: var(--navy); }
.sava-person span { color: var(--muted); font-size: .95rem; }
.sava-person .sava-chip { margin-left: auto; white-space: nowrap; }
.sava-result { text-align: center; padding: 22px 14px 18px; border-radius: 20px; margin: 10px 0;
  border: 1px solid #BBF7D0; background: linear-gradient(160deg, #F0FDF4, #FFFFFF);
  color: var(--text); animation: sava-pop .6s var(--ease) both; }
.sava-result.bad { border-color: #FECACA; background: linear-gradient(160deg, #FEF2F2, #FFFFFF); }
.sava-result h3 { margin: 10px 0 4px; font-size: 1.3rem; color: var(--navy); }
.sava-result p { margin: 0; color: var(--muted); }
.sava-check { width: 64px; height: 64px; margin: 0 auto; }
.sava-check circle { fill: none; stroke: var(--ok); stroke-width: 4; stroke-dasharray: 190;
  stroke-dashoffset: 190; animation: sava-draw .7s var(--ease) forwards; }
.sava-check path { fill: none; stroke: var(--ok); stroke-width: 5; stroke-linecap: round;
  stroke-linejoin: round; stroke-dasharray: 50; stroke-dashoffset: 50; animation: sava-draw .5s var(--ease) .55s forwards; }
.sava-result.bad .sava-check circle, .sava-result.bad .sava-check path { stroke: var(--bad); }

/* ---------- one-time code ---------- */
.sava-code-wrap { text-align: center; padding: 22px 12px 18px; border-radius: 22px; margin: 10px 0;
  border: 1px solid #CBD5E1; box-shadow: var(--shadow);
  background: radial-gradient(360px 160px at 50% 0%, rgba(29,78,216,.12), transparent 70%), #fff;
  animation: sava-pop .5s var(--ease) both; }
.sava-code-label { color: var(--muted); font-size: .86rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; }
.sava-code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 3.6rem;
  font-weight: 800; letter-spacing: .16em; padding-left: .16em; line-height: 1.15; margin: 6px 0 12px;
  color: var(--navy); }
.sava-ttl { height: 8px; border-radius: 99px; background: #E2E8F0; overflow: hidden; }
.sava-ttl span { display: block; height: 100%; width: var(--pct); border-radius: inherit;
  background: linear-gradient(90deg, #16A34A, #4ADE80);
  animation: sava-drain var(--left, 0s) linear forwards; }
@keyframes sava-drain { from { width: var(--pct); } to { width: 0; } }
.sava-ttl.low span { background: linear-gradient(90deg, #F59E0B, #EF4444); }
.sava-ttl-text { margin-top: 8px; color: var(--muted); font-size: .9rem; font-variant-numeric: tabular-nums; }

/* ---------- admin: checklist, KPIs, ranking, QR ---------- */
.sava-checklist { display: grid; gap: 8px; margin: 10px 0 16px; }
.sava-check-item { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 14px;
  border: 1px solid var(--line); background: #fff; box-shadow: var(--shadow); }
.sava-check-item b { color: var(--navy); }
.sava-check-item i { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
  font-style: normal; font-weight: 800; font-size: .92rem; background: #E2E8F0; color: var(--navy); flex: none; }
.sava-check-item.done i { background: var(--ok); color: #fff; }
.sava-check-item.todo { border-color: rgb(var(--accent-rgb)); background: #F6F8FB; }
.sava-check-item span { color: var(--muted); font-size: .92rem; display: block; }
.sava-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin: 6px 0 14px; }
.sava-kpi { position: relative; overflow: hidden; padding: 16px 16px 14px 18px; border-radius: 16px;
  border: 1px solid var(--line); background: #fff; box-shadow: var(--shadow);
  animation: sava-up .5s var(--ease) both; animation-delay: calc(var(--d, 0) * 70ms); }
.sava-kpi::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--sava); }
.sava-kpi b { display: block; font-family: var(--font-head); font-size: 1.8rem; font-weight: 800;
  line-height: 1.1; color: var(--navy); }
.sava-kpi span { color: var(--muted); font-size: .92rem; }
.sava-rank { display: grid; gap: 8px; margin: 8px 0 14px; }
.sava-rank-item { display: flex; align-items: center; gap: 12px; padding: 10px 14px; border-radius: 14px;
  border: 1px solid var(--line); background: #fff; box-shadow: var(--shadow); }
.sava-rank-item i { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
  font-style: normal; font-weight: 800; font-size: .86rem; background: #F1F4F9; color: #1D4ED8; flex: none; }
.sava-rank-item:first-child i { background: #FEF3C7; color: #92400E; }
.sava-rank-item div { flex: 1; min-width: 0; }
.sava-rank-item b { display: block; color: var(--navy); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sava-rank-item span { color: var(--muted); font-size: .9rem; }
.sava-rank-item em { font-style: normal; font-weight: 800; color: var(--navy); white-space: nowrap; }
.sava-qr { background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 12px;
  width: min(240px, 100%); margin: 8px auto; box-shadow: var(--shadow); }
.sava-qr svg { width: 100%; height: auto; display: block; }
.sava-link { word-break: break-all; font-size: .92rem; color: var(--sava); text-align: center; }

/* ---------- SAVA brand card (footer): one more card of the page, in the business's own colors ---------- */
.sava-footer { margin-top: 34px; animation: sava-up .6s var(--ease) both; }
.sava-brandcard { display: flex; align-items: center; justify-content: space-between; gap: 26px; max-width: 980px;
  margin: 0 auto; padding: 22px 24px; border-radius: 22px; border: 1.5px solid rgba(var(--accent-rgb),.6);
  background: #fff; color: var(--navy); line-height: 1.35; }
.sava-brand-id { display: flex; align-items: center; gap: 20px; min-width: 0; }
.sava-brand-logo { flex: none; width: 176px; height: auto; display: block; }
.sava-brand-txt { min-width: 0; padding-left: 20px; border-left: 1px solid rgba(var(--accent-rgb),.6); }
.sava-brand-name { font-size: 1.75rem; font-weight: 800; letter-spacing: -.01em; line-height: 1.1; color: var(--navy); }
.sava-footer-lema { font-size: 1.04rem; font-weight: 500; color: #334155; margin: 6px 0 2px; }
a.sava-footer-site { font-size: .92rem; color: #334155; text-decoration: none; }
a.sava-footer-site:hover { color: var(--navy); text-decoration: underline; }
.sava-footer-links { flex: none; display: grid; gap: 9px; width: 236px; }
.sava-footer-links a.sava-btn { min-height: 52px; border-radius: 14px; border: 2px solid rgb(var(--accent-rgb)); padding: 6px 8px; gap: 9px; font-size: 1rem;
  font-weight: 800; line-height: 1.2; white-space: nowrap; }
.sava-footer-links a.sava-btn small { display: block; font-size: .78rem; font-weight: 700; }
.sava-footer-links a.sava-btn.wa { background: rgb(var(--accent-rgb)); color: var(--accent-ink); }
.sava-footer-links a.sava-btn.ig { background: #fff; color: var(--navy); }
.sava-footer-links a.sava-btn i { flex: none; width: 22px; height: 22px; background: currentColor; }
.sava-footer-links a.sava-btn.wa i { -webkit-mask: __WA_ICON__ center / contain no-repeat; mask: __WA_ICON__ center / contain no-repeat; }
.sava-footer-links a.sava-btn.ig i { -webkit-mask: __IG_ICON__ center / contain no-repeat; mask: __IG_ICON__ center / contain no-repeat; }

/* ---------- stamps with the business logo (businesses with their own logo) ---------- */
.sava-stamps[data-seal] .sava-stamp { width: calc(var(--sz, 54px) * 1.2); height: calc(var(--sz, 54px) * 1.2); }
.sava-stamps[data-seal] .sava-stamp[data-state="filled"] { font-size: 0; border: 2px solid rgb(var(--accent-rgb));
  background: var(--seal) center / cover no-repeat, #fff; }
/* ---------- the stamp the customer just earned ---------- */
.sava-stamp[data-new="1"] { border: 3px solid #FDE68A;
  background: radial-gradient(circle at 30% 25%, rgba(255,255,255,.6), transparent 45%), #F59E0B;
  color: #fff; animation: sava-land 1.1s var(--ease) .35s both, sava-glow 1.8s ease-in-out 1.5s 3; }
/* ---------- customer code entry ---------- */
.st-key-codebox { border: 2px dashed rgb(var(--accent-rgb)); border-radius: 22px; padding: 16px 18px 6px;
  background: linear-gradient(160deg, #F1F4F9, #FFFFFF); animation: sava-up .5s var(--ease) both; }
.st-key-codebox [data-testid="stForm"] { border: 0; padding: 0; background: transparent; box-shadow: none; }
.st-key-codebox [data-testid="stTextInput"] input { font: 800 2rem/1.2 ui-monospace, 'SFMono-Regular', Menlo, monospace;
  letter-spacing: .45em; text-align: center; color: var(--navy); padding: 10px 0 10px .45em; }
.sava-codehead { display: flex; align-items: center; gap: 12px; margin-bottom: 6px; }
.sava-codehead b { display: block; font-family: var(--font-head); font-size: 1.15rem; color: var(--navy); }
.sava-codehead span { color: var(--muted); font-size: .9rem; }
.sava-codehead i { font-style: normal; font-size: 1.9rem; width: 52px; height: 52px; flex: none;
  display: grid; place-items: center; border-radius: 16px; background: #E8ECF3; }
.sava-codehead i img { width: 34px; height: auto; display: block; }
.sava-win { position: relative; overflow: hidden; text-align: center; padding: 18px 16px; margin: 0 0 14px;
  border-radius: 20px; color: #fff; font-family: var(--font-head); font-weight: 800; font-size: 1.35rem;
  background: linear-gradient(135deg, #16A34A, #059669); box-shadow: 0 14px 34px rgba(22,163,74,.3);
  animation: sava-pop .6s var(--ease) both; }
.sava-win small { display: block; margin-top: 4px; font: 500 .95rem var(--font-body, inherit); color: #DCFCE7; }
/* ---------- small refresh button, on the right of the top bar ---------- */
.sava-topbar { padding-right: 150px; }
.st-key-refreshbar { display: flex; flex-direction: row; justify-content: center; margin: 0 0 14px; }
.st-key-refreshbar [data-testid="stButton"] { width: auto; }
.st-key-refreshbar [data-testid^="stBaseButton"] { min-height: 34px; padding: 2px 14px; border-radius: 999px;
  font-size: .9rem; font-weight: 600; background: #fff; border: 1px solid var(--line-strong); color: var(--navy); }
.st-key-refreshbar [data-testid^="stBaseButton"] p { font-size: .9rem; }
/* ---------- color layer: the business color everywhere, not a plain white page ---------- */
[data-testid="stApp"] {
  background:
    radial-gradient(900px 420px at 100% -80px, rgba(var(--accent-rgb),.22), transparent 65%),
    radial-gradient(700px 380px at -10% 40%, rgba(var(--accent-rgb),.12), transparent 70%),
    radial-gradient(800px 420px at 110% 105%, rgba(var(--accent-rgb),.14), transparent 70%),
    linear-gradient(180deg, color-mix(in srgb, rgb(var(--accent-rgb)) 9%, #fff) 0%,
      color-mix(in srgb, rgb(var(--accent-rgb)) 4%, #fff) 100%);
}
.sava-topbar { border-bottom: 0; border-radius: 18px; padding: 10px 16px 12px; margin: 4px 0 10px;
  background: rgba(255,255,255,.72); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
  box-shadow: 0 6px 20px rgba(var(--accent-rgb),.12); border: 1px solid rgba(var(--accent-rgb),.16); }
.sava-hero { background:
    radial-gradient(620px 300px at 88% -20%, rgba(var(--accent-rgb),.60), transparent 62%),
    radial-gradient(380px 220px at 0% 120%, rgba(var(--accent-rgb),.32), transparent 70%),
    linear-gradient(160deg, #0D1117 0%, color-mix(in srgb, rgb(var(--accent-rgb)) 28%, #1E232B) 100%); }
.sava-hero .sava-eyebrow { background: rgba(var(--accent-rgb),.25); }
.sava-eyebrow, .sava-chip { background: rgba(var(--accent-rgb),.10); border-color: rgba(var(--accent-rgb),.28);
  color: color-mix(in srgb, rgb(var(--accent-rgb)) 80%, #0D1117); }
.sava-section::before, .sava-section::after { width: 40px;
  background: linear-gradient(90deg, transparent, rgb(var(--accent-rgb))); }
.sava-section::after { background: linear-gradient(90deg, rgb(var(--accent-rgb)), transparent); }
/* cards: white glass with a colored top edge, they lift when touched */
.sava-panel, [data-testid="stForm"], [data-testid="stExpander"], [data-testid="stMetric"], .sava-step {
  position: relative; border-color: rgba(var(--accent-rgb),.16);
  box-shadow: 0 1px 2px rgba(15,23,42,.04), 0 10px 28px rgba(var(--accent-rgb),.10);
  transition: transform .25s var(--ease), box-shadow .25s var(--ease); }
.sava-panel::before, [data-testid="stForm"]::before { content: ""; position: absolute; left: 18px; right: 18px;
  top: 0; height: 4px; border-radius: 0 0 6px 6px;
  background: linear-gradient(90deg, rgb(var(--accent-rgb)), color-mix(in srgb, rgb(var(--accent-rgb)) 45%, #fff)); }
.sava-panel:hover, .sava-step:hover, [data-testid="stMetric"]:hover { transform: translateY(-3px);
  box-shadow: 0 2px 4px rgba(15,23,42,.05), 0 16px 34px rgba(var(--accent-rgb),.18); }
.sava-panel.soft { background: rgba(var(--accent-rgb),.07); border-color: rgba(var(--accent-rgb),.22); }
.sava-step b { background: linear-gradient(135deg, rgb(var(--accent-rgb)),
    color-mix(in srgb, rgb(var(--accent-rgb)) 60%, #0D1117)); color: var(--accent-ink);
  box-shadow: 0 6px 14px rgba(var(--accent-rgb),.35); }
.sava-fact { background: rgba(var(--accent-rgb),.06); }
/* buttons: colored, with depth, a shine on hover and a press bounce */
[data-testid^="stBaseButton"] { border-radius: 14px; position: relative; overflow: hidden; }
[data-testid^="stBaseButton-primary"] {
  background: linear-gradient(135deg, color-mix(in srgb, rgb(var(--accent-rgb)) 88%, #fff) 0%,
    rgb(var(--accent-rgb)) 45%, color-mix(in srgb, rgb(var(--accent-rgb)) 72%, #0D1117) 100%);
  box-shadow: 0 10px 24px rgba(var(--accent-rgb),.34), inset 0 1px 0 rgba(255,255,255,.25); }
[data-testid^="stBaseButton-primary"]::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(115deg, transparent 30%, rgba(255,255,255,.35) 50%, transparent 70%);
  transform: translateX(-130%); transition: transform .7s var(--ease); }
[data-testid^="stBaseButton-primary"]:hover::after { transform: translateX(130%); }
[data-testid^="stBaseButton-primary"]:hover { background: linear-gradient(135deg, rgb(var(--accent-rgb)) 0%,
    color-mix(in srgb, rgb(var(--accent-rgb)) 66%, #0D1117) 100%); }
[data-testid^="stBaseButton-secondary"] { background: rgba(255,255,255,.85);
  border: 1.5px solid rgba(var(--accent-rgb),.35); color: color-mix(in srgb, rgb(var(--accent-rgb)) 75%, #0D1117);
  box-shadow: 0 4px 12px rgba(var(--accent-rgb),.10); }
[data-testid^="stBaseButton-secondary"] p { color: inherit; }
[data-testid^="stBaseButton-secondary"]:hover { background: rgba(var(--accent-rgb),.10);
  border-color: rgb(var(--accent-rgb)); box-shadow: 0 8px 18px rgba(var(--accent-rgb),.18); }
[data-testid^="stBaseButton"]:active { animation: sava-press .28s var(--ease); }
[data-testid="stFormSubmitButton"] [data-testid^="stBaseButton-primary"] { animation: sava-breathe 2.8s ease-in-out 1.2s 3; }
/* Cliente · Mostrador · Administración: a colored pill bar */
.st-key-viewswitch [data-testid="stButtonGroup"] > div { gap: 6px; padding: 6px; border-radius: 18px;
  background: rgba(255,255,255,.75); border: 1px solid rgba(var(--accent-rgb),.2);
  box-shadow: 0 8px 24px rgba(var(--accent-rgb),.14); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); }
.st-key-viewswitch button { border: 0; background: transparent; color: var(--muted);
  transition: background .25s var(--ease), color .25s, transform .2s var(--ease), box-shadow .25s; }
.st-key-viewswitch button:hover { background: rgba(var(--accent-rgb),.10); color: rgb(var(--accent-rgb)); }
.st-key-viewswitch button[aria-checked="true"] { color: var(--accent-ink);
  background: linear-gradient(135deg, rgb(var(--accent-rgb)), color-mix(in srgb, rgb(var(--accent-rgb)) 70%, #0D1117));
  box-shadow: 0 8px 18px rgba(var(--accent-rgb),.38); animation: sava-pop .35s var(--ease) both; }
.st-key-viewswitch button[aria-checked="true"] p { color: var(--accent-ink); }
/* tabs and inputs in the business color */
[data-testid="stTabs"] [role="tablist"] { background: rgba(var(--accent-rgb),.08); border-color: rgba(var(--accent-rgb),.18); }
[data-testid="stTab"][aria-selected="true"] { color: rgb(var(--accent-rgb));
  box-shadow: 0 6px 16px rgba(var(--accent-rgb),.18); }
[data-testid="stTab"][aria-selected="true"] p { color: color-mix(in srgb, rgb(var(--accent-rgb)) 80%, #0D1117); }
[data-testid="stTabs"] [role="tabpanel"] { animation: sava-up .35s var(--ease) both; }
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"] {
  background: #fff; border-color: rgba(var(--accent-rgb),.28); }
.st-key-codebox { border-color: rgba(var(--accent-rgb),.55);
  background: linear-gradient(160deg, rgba(var(--accent-rgb),.14), rgba(255,255,255,.9)); }
.sava-codehead i { background: rgba(var(--accent-rgb),.16); }
.st-key-refreshbar [data-testid^="stBaseButton"] { background: rgba(255,255,255,.85);
  border-color: rgba(var(--accent-rgb),.3); color: rgb(var(--accent-rgb)); }
/* the refresh icon turns around when the pointer is over it (or it has keyboard focus) */
.st-key-refreshbar [data-testid="stIconMaterial"] { display: inline-block; transition: transform .6s var(--ease); }
.st-key-refreshbar [data-testid^="stBaseButton"]:is(:hover, :focus-visible) [data-testid="stIconMaterial"] {
  transform: rotate(360deg); }
.st-key-refreshbar [data-testid^="stBaseButton"]:active [data-testid="stIconMaterial"] { transform: rotate(540deg); }
/* ---------- keyframes ---------- */
@keyframes sava-land { 0% { opacity: 0; transform: translateY(-60px) scale(1.8) rotate(-25deg); }
  60% { opacity: 1; transform: translateY(4px) scale(.92) rotate(6deg); }
  100% { opacity: 1; transform: none; } }
@keyframes sava-glow { 0%,100% { box-shadow: 0 0 0 0 rgba(253,230,138,.9); }
  50% { box-shadow: 0 0 0 12px rgba(253,230,138,0); } }
@keyframes sava-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-5px); } }
@keyframes sava-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes sava-press { 0% { transform: scale(1); } 40% { transform: scale(.95); } 100% { transform: scale(1); } }
@keyframes sava-breathe { 0%,100% { box-shadow: 0 10px 24px rgba(var(--accent-rgb),.34); }
  50% { box-shadow: 0 10px 24px rgba(var(--accent-rgb),.34), 0 0 0 8px rgba(var(--accent-rgb),.14); } }
@keyframes sava-up { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
@keyframes sava-pop { 0% { opacity: 0; transform: scale(.6); } 70% { transform: scale(1.06); }
  100% { opacity: 1; transform: scale(1); } }
@keyframes sava-ping { 0% { box-shadow: 0 0 0 0 rgba(22,163,74,.55); } 70% { box-shadow: 0 0 0 8px rgba(22,163,74,0); }
  100% { box-shadow: 0 0 0 0 rgba(22,163,74,0); } }
@keyframes sava-ring { 0%,100% { box-shadow: 0 0 0 0 rgba(255,255,255,.6); }
  50% { box-shadow: 0 0 0 9px rgba(255,255,255,0); } }
@keyframes sava-shine { 0%,55% { transform: translateX(-120%); } 100% { transform: translateX(120%); } }
@keyframes sava-fill { from { width: 0; } to { width: var(--pct); } }
@keyframes sava-draw { to { stroke-dashoffset: 0; } }
@keyframes sava-fall { 0% { opacity: 1; transform: translateY(0) rotate(0); }
  100% { opacity: 0; transform: translateY(230px) rotate(540deg); } }

/* ---------- symmetry: everything centered, equal columns ---------- */
.sava-h, .sava-note, [data-testid="stMarkdownContainer"] p.sava-note, [data-testid="stCaptionContainer"],
[data-testid="stApp"] h1, [data-testid="stApp"] h2, [data-testid="stApp"] h3 { text-align: center; }
.sava-panel { text-align: center; }
.sava-panel .sava-facts, .sava-fact { text-align: left; }
[data-testid="stWidgetLabel"] { justify-content: center; text-align: center; width: 100%; gap: 6px; }
[data-testid="stWidgetLabel"] > div { flex: 0 0 auto; }
[data-testid="stWidgetLabel"] p { text-align: center; }
[data-testid="stElementContainer"]:has(> [data-testid="stPageLink"]) { width: 100% !important; }
[data-testid="stPageLink"] { display: flex; justify-content: center; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary > span { justify-content: center; }
[data-testid="stExpander"] summary > span > div { flex: 0 1 auto; width: auto; }
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input { text-align: center; }
[data-testid="stTabs"] [role="tablist"] { justify-content: center; }
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] p { text-align: center; }
[data-testid="stColumn"] { display: flex; flex-direction: column; }
.st-key-sessionbar [data-testid="stColumn"]:first-child { align-items: center; }
[data-testid="stPageLink"] a { justify-content: center; }
.sava-topbar { justify-content: center; flex-wrap: wrap; }
.sava-topbar-pill { margin-left: 0; }
.sava-card-sign { justify-content: center; }

/* ---------- phone: compact, one column, easy to scan ---------- */
@media (max-width: 640px) {
  .st-key-staffnav [data-testid="stPageLink"] a { padding: 9px 4px; gap: 4px; }
  .st-key-staffnav [data-testid="stPageLink"] p { font-size: .8rem; }
  .st-key-staffnav [data-testid="stPageLink"] a > span:first-child { margin-right: 0; }

  [data-testid="stMainBlockContainer"] { padding: .6rem .92rem 2.2rem; }
  [class*="st-key-desk_only_"] { display: none; }
  .sava-topbar { padding: 6px 2px 10px; gap: 10px; }
  .sava-topbar img { height: 24px; }
  .sava-topbar-title { font-size: .9rem; }
  .sava-topbar-pill { display: none; }
  .st-key-codebox [data-testid="stTextInput"] input { font-size: 1.6rem; letter-spacing: .35em; }
  .sava-win { font-size: 1.15rem; }
  .sava-hero { grid-template-columns: 1fr; justify-items: center; text-align: center; gap: 10px;
    padding: 16px 14px; margin: 6px 0 12px; border-radius: 18px; }
  .sava-hero-logo { width: 68px; height: 68px; border-radius: 18px; }
  .sava-hero h1 { font-size: 1.45rem; }
  .sava-hero p { font-size: .92rem; }
  .sava-eyebrow { margin-bottom: 4px; }
  .sava-steps { gap: 6px; margin: 8px 0 12px; }
  .sava-step { padding: 10px 4px; font-size: .74rem; }
  .sava-step b { width: 24px; height: 24px; margin-bottom: 5px; font-size: .86rem; }
  .sava-qa { min-height: 76px; padding: 10px 12px; gap: 10px; }
  .sava-flow { padding: 12px 8px 10px; }
  .sava-flow-steps { gap: 6px; }
  .sava-flow-step { padding: 8px 4px; }
  .sava-flow-step b { font-size: .86rem; }
  .sava-flow-step small { font-size: .74rem; }
  .sava-nudge b { font-size: 1.35rem; }
  .sava-panel { padding: 14px; }
  [data-testid="stForm"] { padding: 14px 12px 10px; }
  .sava-card { padding: 16px 14px 14px; border-radius: 20px; }
  .sava-code { font-size: 2.7rem; }
  .sava-kpis { grid-template-columns: 1fr 1fr; gap: 8px; }
  .sava-kpi { padding: 12px 12px 12px 14px; }
  .sava-kpi b { font-size: 1.45rem; }
  .sava-kpi:last-child:nth-child(odd) { grid-column: 1 / -1; }
  [data-testid="stTabs"] [role="tablist"] { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; }
  [data-testid="stTab"] { padding: 8px 10px; flex: 0 0 auto; }
  [data-testid="stTab"] p { font-size: .92rem; white-space: nowrap; }
  .sava-brandcard { flex-direction: column; align-items: stretch; gap: 18px; max-width: 470px; padding: 28px 18px 18px; }
  .sava-brand-id { align-items: flex-start; gap: 16px; }
  .sava-brand-id { flex-direction: column; }
  .sava-brand-txt { padding-left: 0; border-left: 0; }
  .sava-brand-name { font-size: 1.5rem; }
  .sava-footer-links { width: 100%; grid-template-columns: repeat(auto-fit, minmax(158px, 1fr)); }
  .sava-footer-links a.sava-btn { font-size: .95rem; padding: 6px 4px; gap: 7px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .001ms !important; animation-iteration-count: 1 !important;
    animation-delay: 0ms !important; transition-duration: .001ms !important; }
  .sava-confetti { display: none; }
}
</style>
"""

# Client businesses: their color, strong, on every surface. SAVA only appears in the footer card.
_CLIENT = """
<style>
[data-testid="stApp"] {
  --deep: color-mix(in srgb, rgb(var(--accent-rgb)) 5%, #0A0A0B);
  --deep-2: color-mix(in srgb, rgb(var(--accent-rgb)) 20%, #0A0A0B);
  --tone: color-mix(in srgb, rgb(var(--accent-rgb)) 58%, #0B0D13);
  --sava: var(--tone);
  background: linear-gradient(180deg, color-mix(in srgb, rgb(var(--accent-rgb)) 38%, #fff) 0,
    #fff 620px, #fff 70%, color-mix(in srgb, rgb(var(--accent-rgb)) 26%, #fff) 100%); }
.sava-hero { padding: 34px 26px 32px; border: 2px solid rgb(var(--accent-rgb));
  background: radial-gradient(560px 300px at 50% -30%, rgba(var(--accent-rgb),.55), transparent 68%),
    linear-gradient(165deg, var(--deep-2), var(--deep) 62%);
  box-shadow: 0 20px 46px rgba(11,13,19,.34); }
.sava-hero::after { border-color: rgba(var(--accent-rgb),.22); }
.sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { width: 168px; height: 168px; border-radius: 50%;
  border: 3px solid rgb(var(--accent-rgb)); box-shadow: 0 0 0 6px rgba(var(--accent-rgb),.22), 0 16px 38px rgba(0,0,0,.45); }
.sava-hero-logo i { font: 800 3.4rem/1 var(--font-head); color: var(--tone); }
.sava-hero h1 { font-size: 2.5rem; }
.sava-hero p { color: #F1F5F9; font-weight: 600; }
.sava-hero .sava-eyebrow { background: rgb(var(--accent-rgb)); border-color: transparent; color: var(--accent-ink); }
.sava-clientbar { display: flex; align-items: center; justify-content: center; gap: 18px; padding: 16px 20px;
  margin: 6px 0 14px; border-radius: 22px; border: 2px solid rgb(var(--accent-rgb)); color: #fff;
  background: linear-gradient(120deg, var(--deep-2), var(--deep) 70%); box-shadow: 0 14px 32px rgba(11,13,19,.3); }
.sava-card-title { display: flex; align-items: center; gap: 12px; color: #fff; }
.sava-panel, [data-testid="stForm"], [data-testid="stExpander"], [data-testid="stMetric"], .sava-step,
.sava-person, .sava-kpi, .sava-check-item, .sava-rank-item, .sava-qr {
  border: 1.5px solid rgba(var(--accent-rgb),.6); box-shadow: 0 10px 26px rgba(var(--accent-rgb),.24); }
.sava-panel::before, [data-testid="stForm"]::before { height: 6px; background: rgb(var(--accent-rgb)); }
.sava-step { font-weight: 700; }
.sava-fact { background: rgba(var(--accent-rgb),.16); }
.sava-fact span, .sava-person span { color: #334155; }
.sava-eyebrow, .sava-chip { background: rgb(var(--accent-rgb)); border-color: transparent; color: var(--accent-ink); }
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"] {
  background: #fff !important; border: 2px solid rgba(var(--accent-rgb),.75) !important; }
[data-testid="stTextInputRootElement"] input, [data-testid="stNumberInputContainer"] input { background: #fff; }
[data-testid="InputInstructions"], .sava-hero [data-testid="stHeaderActionElements"] { display: none; }
[data-testid^="stBaseButton-primary"] { font-weight: 800; }
[data-testid^="stBaseButton-primary"] p { font-weight: 800; }
[data-testid^="stBaseButton-secondary"] { background: #fff; border: 2px solid rgb(var(--accent-rgb)); color: var(--deep); }
[data-testid^="stBaseButton-secondary"]:hover { color: var(--deep); background: rgba(var(--accent-rgb),.22); }
/* "Pagar" is a link: the business's dark tone, so it stands out from the card button */
[data-testid="stLinkButton"] a, [data-testid="stLinkButton"] a:hover, [data-testid="stLinkButton"] a:visited {
  background: linear-gradient(120deg, var(--deep-2), var(--deep)); color: #fff; min-height: 3.5rem;
  border: 2px solid rgb(var(--accent-rgb)); border-radius: 16px; box-shadow: 0 12px 26px rgba(11,13,19,.28); }
[data-testid="stLinkButton"] a p { color: #fff; font-weight: 800; font-size: 1.12rem; }
.st-key-viewswitch [data-testid="stButtonGroup"] > div { background: var(--deep); border: 2px solid rgb(var(--accent-rgb)); }
.st-key-viewswitch button, .st-key-viewswitch button p { color: #F1F5F9; }
.st-key-viewswitch button:hover, .st-key-viewswitch button:hover p { color: #fff; background: rgba(var(--accent-rgb),.3); }
.st-key-viewswitch button[aria-checked="true"] { background: rgb(var(--accent-rgb)) !important; }
.st-key-viewswitch button[aria-checked="true"] p { color: var(--accent-ink) !important; font-weight: 800; background: none !important; }
.st-key-guide_topic button[aria-checked="true"] { background: rgb(var(--accent-rgb)) !important; border-color: rgb(var(--accent-rgb)) !important; }
.st-key-guide_topic button[aria-checked="true"] p { color: var(--accent-ink) !important; font-weight: 800; }
.sava-qa { border: 1.5px solid rgba(var(--accent-rgb),.6); }
.st-key-refreshbar [data-testid^="stBaseButton"] { background: #fff; border: 1.5px solid rgb(var(--accent-rgb)); color: var(--deep); }
[data-testid="stTabs"] [role="tablist"] { background: rgba(var(--accent-rgb),.3); border: 1.5px solid rgb(var(--accent-rgb)); }
[data-testid="stTab"], [data-testid="stTab"] p { color: #1E232B; font-weight: 700; }
[data-testid="stTab"][aria-selected="true"] { background: var(--deep); }
[data-testid="stTab"][aria-selected="true"] p { color: #fff; }
.st-key-codebox { border: 3px dashed rgb(var(--accent-rgb)); background: #fff; }
.sava-codehead i { background: rgba(var(--accent-rgb),.35); }
.sava-code-wrap { border: 2px solid rgb(var(--accent-rgb));
  background: radial-gradient(360px 180px at 50% 0%, rgba(var(--accent-rgb),.4), transparent 72%), #fff; }
.sava-card { border: 2px solid rgb(var(--accent-rgb));
  background: radial-gradient(420px 240px at 100% 0%, rgba(var(--accent-rgb),.55), transparent 70%),
    linear-gradient(155deg, var(--deep-2), var(--deep) 70%); }
.sava-stamp { border-color: rgba(var(--accent-rgb),.85); }
.sava-stamp[data-state="empty"] { color: #F1F5F9; }
.sava-meter span { background: linear-gradient(90deg, rgb(var(--accent-rgb)), color-mix(in srgb, rgb(var(--accent-rgb)) 55%, #fff)); }
.sava-kpi::before { background: rgb(var(--accent-rgb)); width: 6px; }
.sava-rank-item i { background: rgb(var(--accent-rgb)); color: var(--accent-ink); }
.sava-note, [data-testid="stMarkdownContainer"] p.sava-note, [data-testid="stCaptionContainer"] p { color: #334155; }
@media (max-width: 640px) {
  .sava-hero { padding: 22px 14px 20px; }
  .sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { width: 138px; height: 138px; border-radius: 50%; }
  .sava-hero h1 { font-size: 1.85rem; }
  .sava-hero p { font-size: 1rem; }
}
</style>
"""

# SAVA's own program: the same layout as a client's, in graphite, white and one dark blue (the
# palette of its payment page). Tints are graphite, so no surface turns light blue.
_SAVA = """
<style>
[data-testid="stApp"] { --deep: #0D1117; --deep-2: #1E232B; --tone: #1D4ED8;
  background: linear-gradient(180deg, #C3C9D4 0, #F6F8FB 620px, #F6F8FB 72%, #D5DAE3 100%); }
.sava-hero, .sava-card { background: radial-gradient(520px 300px at 88% -12%, rgba(29,78,216,.7), transparent 66%),
    linear-gradient(165deg, #1E232B, #0D1117 64%); }
.sava-hero::after { display: none; }
.sava-hero-logo:has(img[src*="sava-logo-blanco"]), .sava-hero-logo:not(.sava-bird-wrap):has(img[src*="sava-logo-blanco"]) {
  width: min(300px, 70vw); height: auto; background: none; border: 0; border-radius: 0; box-shadow: none; overflow: visible; }
.sava-hero-logo img[src*="sava-logo-blanco"] { width: 100%; height: auto; object-fit: contain; border-radius: 0;
  filter: drop-shadow(0 12px 28px rgba(29,78,216,.6)); }
.sava-clientbar img[src*="sava-logo-blanco"] { width: 132px; height: auto; border: 0; border-radius: 0; object-fit: contain; }
.sava-card-logo[src*="sava-logo-blanco"] { width: 92px; height: auto; border: 0; border-radius: 0; object-fit: contain; }
.sava-panel, [data-testid="stForm"], [data-testid="stExpander"], [data-testid="stMetric"], .sava-step,
.sava-person, .sava-kpi, .sava-check-item, .sava-rank-item, .sava-qr { box-shadow: 0 10px 26px rgba(13,17,23,.13); }
.sava-panel.soft { background: #fff; }
.sava-fact { background: #E9EDF5; }
.sava-codehead i { background: #E9EDF5; }
.sava-code-wrap { background: #fff; }
[data-testid="stTabs"] [role="tablist"] { background: #DDE2EB; }
[data-testid^="stBaseButton-secondary"]:hover { background: #E9EDF5; }
@media (max-width: 640px) {
  .sava-hero-logo:not(.sava-bird-wrap):has(img[src*="sava-logo-blanco"]) { width: min(220px, 60vw); }
}
</style>
"""

# 0.12: compact customer portal, numbered staff steps, status lines and the refresh icon.
_COMPACT = """
<style>
/* ---------- customer portal: one row of small icon buttons ---------- */
.sava-quick[data-layout="row"] { grid-template-columns: repeat(var(--n, 3), minmax(0, 1fr)); gap: 8px; margin: 0 0 10px; }
.sava-quick[data-layout="row"] .sava-qa { flex-direction: column; justify-content: center; gap: 4px; min-height: 64px;
  padding: 8px 4px; border-radius: 14px; text-align: center; }
.sava-quick[data-layout="row"] .sava-qa i { width: 36px; height: 36px; border-radius: 11px; }
.sava-quick[data-layout="row"] .sava-qa svg { width: 19px; height: 19px; }
.sava-quick[data-layout="row"] .sava-qa b { font-size: .8rem; line-height: 1.1; }
/* ---------- "Cómo sumo" as a compact 3-step strip ---------- */
.sava-flow { padding: 10px 10px 8px; margin: 2px 0 10px; }
.sava-flow-bar { height: 6px; margin: 0 6px 8px; }
.sava-flow-step { padding: 6px 4px; }
.sava-flow-step i { width: 30px; height: 30px; margin: 0 auto 4px; font-size: .9rem; }
.sava-flow-step b { font-size: .88rem; }
.sava-flow-step small { font-size: .76rem; line-height: 1.3; margin-top: 2px; }
/* ---------- prizes right under the card, one compact line each ---------- */
.sava-prizes { gap: 6px; margin: 4px 0 10px; }
.sava-prize { padding: 8px 12px; gap: 10px; }
.sava-prize > i { width: 34px; height: 34px; border-radius: 11px; }
.sava-section { margin: 12px 0 8px; }
/* ---------- staff: numbered steps and big clear buttons ---------- */
.sava-stephead { display: flex; align-items: center; gap: 12px; margin: 14px 0 8px; text-align: left; }
.sava-stephead i { flex: none; display: grid; place-items: center; width: 36px; height: 36px; border-radius: 50%;
  font-style: normal; font-weight: 800; background: rgb(var(--accent-rgb)); color: var(--accent-ink); }
.sava-stephead[data-done="1"] i { background: var(--ok); color: #fff; }
.sava-stephead b { display: block; color: var(--navy); font-size: 1.02rem; line-height: 1.25; }
.sava-stephead span { display: block; margin-top: 2px; color: #334155; font-size: .86rem; line-height: 1.35; }
.st-key-counter [data-testid^="stBaseButton-primary"], .st-key-adminbox [data-testid^="stBaseButton-primary"] {
  min-height: 3.3rem; border-radius: 14px; }
.st-key-counter [data-testid^="stBaseButton-primary"] p, .st-key-adminbox [data-testid^="stBaseButton-primary"] p {
  font-size: 1.08rem; }
/* ---------- status lines (Google Wallet, security) ---------- */
.sava-status { display: flex; align-items: flex-start; gap: 12px; padding: 12px 14px; margin: 6px 0 10px; text-align: left;
  border-radius: 14px; border: 1.5px solid #FCD34D; background: #FFFBEB; }
.sava-status i { flex: none; width: 12px; height: 12px; margin-top: 6px; border-radius: 50%; background: var(--gold); }
.sava-status[data-state="ok"] { border-color: #86EFAC; background: #F0FDF4; }
.sava-status[data-state="ok"] i { background: var(--ok); }
.sava-status b { display: block; color: var(--navy); }
.sava-status span { display: block; margin-top: 2px; font-size: .88rem; color: #334155; }
.st-key-refreshbar { margin-bottom: 10px; }
@media (max-width: 640px) {
  .sava-quick[data-layout="row"] { gap: 6px; }
  .sava-quick[data-layout="row"] .sava-qa { min-height: 58px; padding: 6px 2px; gap: 3px; }
  .sava-quick[data-layout="row"] .sava-qa b { font-size: .74rem; }
  .sava-flow { padding: 8px 6px 6px; }
  .sava-flow-step i { width: 28px; height: 28px; }
  .sava-flow-step b { font-size: .8rem; }
  .sava-flow-step small { font-size: .7rem; }
  .sava-section { margin: 8px 0 6px; }
  .sava-hero { padding: 14px 12px; margin: 4px 0 10px; }
  .sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { width: 92px; height: 92px; }
  .sava-hero h1 { font-size: 1.5rem; }
  .sava-hero p { font-size: .92rem; }
  .st-key-refreshbar { margin-bottom: 6px; }
  .st-key-viewswitch { margin-bottom: 8px; }
  .sava-stephead { margin: 10px 0 6px; }
}
@media (prefers-reduced-motion: reduce) {
  .st-key-refreshbar [data-testid="stIconMaterial"],
  .st-key-refreshbar [data-testid^="stBaseButton"]:is(:hover, :focus-visible, :active) [data-testid="stIconMaterial"] {
    transition: none; transform: none; }
}
</style>
"""

# 0.14: one centered column, calm and fast. Last block on purpose: it wins over the older ones.
_SIMPLE = """
<style>
/* ---------- one centered column on computers and phones ---------- */
[data-testid="stMainBlockContainer"] { max-width: 760px; margin: 0 auto; padding-left: 1rem;
  padding-right: 1rem; animation: none; }
/* ---------- nothing slides in: the page is readable as soon as it arrives ---------- */
.sava-hero, .sava-hero-logo, .sava-panel, .sava-step, .sava-flow, .sava-flow-step, .sava-flow-bar span,
.sava-qa, .sava-card, .sava-card-shine, .sava-meter span, .sava-nudge, .sava-nudge-bar span, .sava-prize,
.sava-prize-bar span, .sava-person, .sava-kpi, .sava-footer, .sava-topbar-pill::before,
.sava-stamp[data-state="filled"], .st-key-codebox, [data-testid="stTabs"] [role="tabpanel"],
.st-key-viewswitch button[aria-checked="true"] { animation: none; }
.sava-card-shine, .sava-hero::after { display: none; }
.sava-panel:hover, .sava-step:hover, [data-testid="stMetric"]:hover { transform: none; }
.sava-topbar, .st-key-viewswitch [data-testid="stButtonGroup"] > div {
  backdrop-filter: none; -webkit-backdrop-filter: none; }
/* ---------- compact headers ---------- */
.sava-hero { padding: 20px 16px; gap: 8px; margin: 0 0 12px; }
.sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { width: 104px; height: 104px; }
.sava-hero-logo i { font-size: 2.2rem; }
.sava-hero h1 { font-size: 1.9rem; }
.sava-hero p { margin-top: .2rem; font-size: 1rem; }
.sava-clientbar { padding: 12px 56px; margin: 0 0 10px; gap: 14px; }
.sava-clientbar img, .sava-clientbar i { width: 54px; height: 54px; }
.sava-clientbar i { font-size: 1.2rem; }
.sava-clientbar b { font-size: 1.3rem; }
/* "Actualizar": a round icon on the header's corner, so it takes no row of its own */
[data-testid="stMainBlockContainer"] { position: relative; }
[data-testid="stLayoutWrapper"]:has(> .st-key-refreshbar) { height: 0; margin-top: -1rem; }
.st-key-refreshbar { position: absolute; top: 1.85rem; right: 1.85rem; width: auto; margin: 0; z-index: 5; }
.st-key-refreshbar [data-testid^="stBaseButton"] { width: 36px; min-height: 36px; padding: 0; }
.st-key-refreshbar [data-testid^="stBaseButton"] p { font-size: 0; }
.st-key-refreshbar [data-testid="stIconMaterial"] { font-size: 1.25rem; margin: 0; }
/* ---------- selector, session and tabs: centered, never cut off ---------- */
.st-key-viewswitch { max-width: 100%; margin: 0 auto 10px; }
[data-testid="stLayoutWrapper"]:has(> .st-key-sava_cookie) { display: none; }
.st-key-viewswitch button { min-width: 0; padding-left: 4px; padding-right: 4px; }
.st-key-sessionbar [data-testid="stHorizontalBlock"] { justify-content: center; align-items: center; gap: 12px; }
.st-key-sessionbar [data-testid="stColumn"] { flex: 0 0 auto !important; width: auto !important; }
.st-key-sessionbar [data-testid^="stBaseButton"] { min-height: 2.4rem; min-width: 6rem; }
[data-testid="stTabs"] [role="tablist"] { flex-wrap: nowrap; overflow: visible; gap: 4px; }
[data-testid="stTab"] { flex: 1 1 0; min-width: 0; padding: 8px 4px; }
[data-testid="stTab"] p { white-space: normal; line-height: 1.2; text-align: center; }
/* ---------- "Cómo sumo": three equal steps, inside the card ---------- */
.sava-flow-steps { grid-template-columns: repeat(3, minmax(0, 1fr)); padding: 0; }
[data-testid="stMarkdownContainer"] ol.sava-flow-steps li { margin: 0; padding: 6px 4px; }
/* ---------- smaller signature card ---------- */
.sava-footer { margin-top: 18px; }
.sava-brandcard { padding: 18px 18px 16px; gap: 16px; }
.sava-brand-logo { width: 118px; }
.sava-brand-name { font-size: 1.25rem; }
.sava-footer-lema { font-size: .9rem; margin-top: 4px; }
.sava-footer-links a.sava-btn { min-height: 44px; }
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding: .6rem .7rem 1.6rem; }
  .sava-hero { padding: 14px 12px; margin-bottom: 10px; }
  .sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { width: 80px; height: 80px; }
  .sava-hero h1 { font-size: 1.45rem; }
  .sava-hero p { font-size: .9rem; }
  .sava-clientbar { padding: 10px 48px; }
  .sava-clientbar img, .sava-clientbar i { width: 44px; height: 44px; }
  .sava-clientbar b { font-size: 1.1rem; }
  .st-key-refreshbar { top: 1.35rem; right: 1.35rem; }
  .st-key-viewswitch button p { font-size: .86rem; }
  [data-testid="stTab"] p { font-size: .84rem; white-space: normal; }
  .sava-brandcard { padding: 18px 14px 14px; gap: 10px; align-items: center; text-align: center; }
  .sava-brand-id { align-items: center; gap: 8px; }
  .sava-footer-links { grid-template-columns: 1fr 1fr; gap: 8px; }
}
</style>
"""

_HIDE_SIDEBAR = """
<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] { display: none; }
</style>
"""


def chrome_accent(accent: str) -> str:
    """The business color when it reads on a white page, else SAVA blue (e.g. for ``#FFFFFF``)."""
    color = safe_color(accent, ACCENT)
    return ACCENT if relative_luminance(color) > MAX_ACCENT_LUMINANCE else color


# Own look of a business (``Business.style``), on top of the shared layout.
_STYLES = {"frasco": FRASCO}


def css(accent: str = ACCENT, *, hide_sidebar: bool = False, style: str = "") -> str:
    """Full style block for a page. ``accent`` tints the stamps and primary actions; ``style`` is
    the business's own look (empty: the standard one)."""
    color = chrome_accent(accent)
    r, g, b = rgb_triplet(color)
    block = (
        _BASE.replace("__ACCENT_RGB__", f"{r}, {g}, {b}")
        .replace("__ACCENT_INK__", ink_for(color))
        .replace("__ACCENT_DARK__", GREEN if color == ACCENT else on_dark(color))
        .replace("__ACCENT__", color)
        .replace("__WA_ICON__", WA_ICON)
        .replace("__IG_ICON__", IG_ICON)
    )
    block += _CLIENT
    if color == ACCENT:  # SAVA itself: its own palette, no light-blue wash
        block += _SAVA
    block += _COMPACT + _SIMPLE + _STYLES.get(style, "")
    return block + (_HIDE_SIDEBAR if hide_sidebar else "")
