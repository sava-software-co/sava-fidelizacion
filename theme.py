"""Single source of visual identity: SAVA base palette + per-business accent."""

from __future__ import annotations

BG = "#0D1117"
SURFACE = "#1E232B"
ACCENT = "#2563EB"
TEXT = "#FFFFFF"
MUTED = "#9CA3AF"

# Only native selectors (data-testid / semantic tags); never .st-emotion-cache-*.
_CSS = """
<style>
[data-testid="stMainBlockContainer"] { max-width: 640px; padding-top: 4.5rem; }
.sava-brand { display:flex; align-items:center; gap:12px; margin-bottom:8px; }
.sava-brand img { width:48px; height:48px; border-radius:10px; object-fit:cover; }
.sava-brand h1 { font-size:1.5rem; margin:0; padding:0; }
.sava-card { background:%(surface)s; border-radius:16px; padding:16px; margin:8px 0 16px; }
.sava-stamps { display:flex; flex-wrap:wrap; gap:8px; justify-content:center; }
.sava-stamp { width:44px; height:44px; border-radius:50%%; display:flex; align-items:center;
  justify-content:center; font-weight:700; color:#fff; }
.sava-reward { text-align:center; margin-top:12px; color:%(muted)s; }
.sava-banner { background:%(accent)s; color:#fff; border-radius:12px; padding:14px;
  text-align:center; font-weight:700; margin:8px 0; }
.sava-code { font-family:ui-monospace,Menlo,monospace; font-size:3.4rem; font-weight:800;
  letter-spacing:.25em; text-align:center; background:%(surface)s; border-radius:16px;
  padding:16px 0 16px .25em; }
.sava-footer { display:flex; align-items:center; justify-content:center; gap:8px;
  margin-top:32px; color:%(muted)s; font-size:.85rem; }
.sava-footer img { width:24px; height:24px; border-radius:6px; }
.sava-note { color:%(muted)s; font-size:.85rem; }
@media (max-width: 400px) { .sava-code { font-size:2.6rem; } }
</style>
"""


def css(accent: str = ACCENT) -> str:
    return _CSS % {"surface": SURFACE, "muted": MUTED, "accent": accent}
