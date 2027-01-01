"""SAVA brand constants and small HTML builders shared by every page (no business logic)."""

from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path

from sava_loyalty.sanitize import is_http_url

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"  # uploaded business logos
# Brand images are served as files (server.enableStaticServing): the browser downloads and caches
# them once instead of receiving ~100 KB of base64 on every click.
STATIC = ROOT / "static"
STATIC_URL = "app/static"  # relative on purpose: also works inside Streamlit Cloud's /~/+/ frame

LEMA = "En SAVA Llevamos La Tecnología A Tu Negocio Para Hacerlo Crecer"
WHATSAPP_URL = "https://wa.me/573222074527"  # same line as sava-web and the other SAVA apps
INSTAGRAM_URL = "https://www.instagram.com/savasoftware/"

SITE_URL = "https://savasoftware.streamlit.app"

COLIBRI = STATIC / "sava-colibri.png"  # white bird, for the blue hero
COLIBRI_AZUL = (
    STATIC / "sava-colibri-azul.png"
)  # graphite bird (company logo colour), for white surfaces
LOGO_WHITE = STATIC / "sava-logo-blanco.png"  # official logo in white, for dark surfaces
WORDMARK = (
    STATIC / "sava-logo-color.png"
)  # official dark logo (sava-web logo_oscuro), for the white page
ICON = STATIC / "sava-icon.png"


@lru_cache(maxsize=16)
def _encoded(file: str, mtime_ns: int) -> str:
    """Base64 of a file, kept while the file does not change (mtime in the key)."""
    del mtime_ns
    return base64.b64encode(Path(file).read_bytes()).decode()


def _resolve(text: str) -> Path:
    return Path(text) if Path(text).is_absolute() else ROOT / text


def image_src(path: str | Path) -> str | None:
    """Best ``src`` for an image: a cacheable static URL for SAVA's own images (also an old
    ``assets/...`` path that now lives in ``static/``), the URL itself for http(s), else a
    ``data:`` URI. ``None`` when the file does not exist."""
    text = str(path)
    if is_http_url(text):
        return text
    file = _resolve(text).resolve()
    if not any(file.is_relative_to(folder.resolve()) for folder in (STATIC, ASSETS)):
        return None  # only our own image folders, never another file of the server
    static = STATIC / file.name
    if file.parent in (STATIC.resolve(), ASSETS.resolve()) and static.is_file():
        return f"{STATIC_URL}/{file.name}"
    return data_uri(file)


def data_uri(path: str | Path) -> str | None:
    """``data:`` URI of a local image (or the URL itself when it is plain http/https)."""
    text = str(path)
    if is_http_url(text):
        return text
    file = _resolve(text)
    if not file.is_file():
        return None
    mime = "image/png" if file.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{_encoded(str(file), file.stat().st_mtime_ns)}"


def topbar_html(title: str = "Fidelización", pill: str = "") -> str:
    """Slim SAVA bar on top of every page: wordmark, product name and an optional status pill."""
    mark = image_src(WORDMARK)
    img = f'<img src="{mark}" alt="SAVA Software">' if mark else "<b>SAVA</b>"
    tag = f'<span class="sava-topbar-pill">{html.escape(pill)}</span>' if pill else ""
    return (
        f'<div class="sava-topbar">{img}<span class="sava-topbar-sep"></span>'
        f'<span class="sava-topbar-title">{html.escape(title)}</span>{tag}</div>'
    )


def client_bar_html(name: str, logo_uri: str | None, view: str) -> str:
    """Staff header: the business's own logo and name with the open view (SAVA is in the footer)."""
    mark = f'<img src="{html.escape(logo_uri)}" alt="">' if logo_uri else f"<i>{initials(name)}</i>"
    return (
        f'<div class="sava-clientbar">{mark}<div><b>{html.escape(name)}</b>'
        f"<span>{html.escape(view)}</span></div></div>"
    )


def initials(name: str) -> str:
    """Up to two initials, for a business without a logo."""
    letters = "".join(p[0] for p in name.split()[:2]) or "·"
    return html.escape(letters.upper())


def _icon(body: str, stroke: str) -> str:
    """Small line icon as an image (Streamlit's markdown strips inline <svg>)."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
        f"stroke='{stroke}' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
        f"{body}</svg>"
    )
    return f'<img alt="" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">'


_WA_ICON = _icon(
    "<path d='M3 21l1.7-5A8.5 8.5 0 1 1 8 19.3L3 21z'/><path d='M9 10c0 3 2 5 5 5l1.3-1.3-2-1-1 "
    ".8c-1-.4-1.8-1.2-2.2-2.2l.8-1-1-2L9 10z'/>",
    "#06301A",
)
_IG_ICON = _icon(
    "<rect x='3' y='3' width='18' height='18' rx='5'/><circle cx='12' cy='12' r='4'/>"
    "<circle cx='17.5' cy='6.5' r='1' fill='#FFFFFF'/>",
    "#FFFFFF",
)


def footer_html() -> str:
    """SAVA brand card: official white logo, name, lema, site link and WhatsApp / Instagram buttons."""
    site = SITE_URL.removeprefix("https://")
    return (
        '<div class="sava-footer"><div class="sava-brandcard"><div class="sava-brand-id">'
        f'<img class="sava-brand-logo" src="{image_src(LOGO_WHITE)}" alt="Logo de SAVA">'
        '<div class="sava-brand-txt"><div class="sava-brand-name">SAVA Software</div>'
        f'<div class="sava-footer-lema">{html.escape(LEMA)}</div>'
        f'<a class="sava-footer-site" href="{SITE_URL}" target="_blank" rel="noopener noreferrer">'
        f"{site}</a></div></div>"
        '<div class="sava-footer-links">'
        f'<a class="sava-btn wa" href="{WHATSAPP_URL}" target="_blank" rel="noopener noreferrer">'
        f"{_WA_ICON}<span><small>WhatsApp</small>Da clic aquí</span></a>"
        f'<a class="sava-btn ig" href="{INSTAGRAM_URL}" target="_blank" rel="noopener noreferrer">'
        f"{_IG_ICON}<span><small>Instagram</small>Da clic aquí</span></a>"
        "</div></div></div>"
    )


def hero_html(
    name: str, logo_uri: str | None, tagline: str = "", *, eyebrow: str = "", bird_fallback: bool
) -> str:
    """Business header: its logo, or its initials. ``bird_fallback`` (SAVA's own screens, before a
    business exists) shows the SAVA hummingbird instead."""
    wrap = "sava-hero-logo"
    if logo_uri:
        img = f'<img src="{html.escape(logo_uri)}" alt="logo">'
    elif bird_fallback and (bird := image_src(COLIBRI)):
        img = f'<img class="sava-bird" src="{bird}" alt="SAVA">'
        wrap += " sava-bird-wrap"
    else:
        img = f"<i>{initials(name)}</i>"
    chip = f'<div class="sava-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    sub = f"<p>{html.escape(tagline)}</p>" if tagline else ""
    return (
        f'<div class="sava-hero"><div class="{wrap}">{img}</div>'
        f"<div>{chip}<h1>{html.escape(name)}</h1>{sub}</div></div>"
    )
