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

LEMA = "SAVA Lleva La Tecnología A Tu Negocio Para Hacerlo Crecer"
WHATSAPP_URL = "https://wa.me/573222074527"  # same line as sava-web and the other SAVA apps
INSTAGRAM_URL = "https://www.instagram.com/savasoftware/"

SITE_URL = "https://savasoftware.streamlit.app"

COLIBRI = STATIC / "sava-colibri.png"  # white bird, for the blue hero
COLIBRI_AZUL = (
    STATIC / "sava-colibri-azul.png"
)  # graphite bird (company logo colour), for white surfaces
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


def footer_html() -> str:
    """SAVA brand card: big wordmark, name, lema, site link and WhatsApp / Instagram buttons."""
    mark = image_src(WORDMARK)
    img = f'<img class="sava-wordmark" src="{mark}" alt="SAVA Software">' if mark else ""
    site = SITE_URL.removeprefix("https://")
    return (
        '<div class="sava-footer"><div class="sava-brandcard">'
        f"{img}"
        "<div>"
        '<div class="sava-brand-name">SAVA Software</div>'
        f'<div class="sava-footer-lema">{html.escape(LEMA)}</div>'
        f'<a class="sava-footer-site" href="{SITE_URL}" target="_blank" rel="noopener noreferrer">'
        f"{site}</a>"
        "</div>"
        '<div class="sava-footer-links">'
        f'<a class="sava-btn wa" href="{WHATSAPP_URL}" target="_blank" rel="noopener noreferrer">'
        "WhatsApp</a>"
        f'<a class="sava-btn ig" href="{INSTAGRAM_URL}" target="_blank" rel="noopener noreferrer">'
        "Instagram</a>"
        "</div></div></div>"
    )


def hero_html(
    name: str, logo_uri: str | None, tagline: str = "", *, eyebrow: str = "", bird_fallback: bool
) -> str:
    """Business header: logo (or the SAVA hummingbird) beside the name on computers, stacked on
    phones."""
    wrap = "sava-hero-logo"
    if logo_uri:
        img = f'<img src="{html.escape(logo_uri)}" alt="logo">'
    elif bird_fallback and (bird := image_src(COLIBRI)):
        img = f'<img class="sava-bird" src="{bird}" alt="SAVA">'
        wrap += " sava-bird-wrap"
    else:
        img = ""
    chip = f'<div class="sava-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    sub = f"<p>{html.escape(tagline)}</p>" if tagline else ""
    logo = f'<div class="{wrap}">{img}</div>' if img else ""
    cls = "sava-hero" if img else "sava-hero no-logo"
    return f'<div class="{cls}">{logo}<div>{chip}<h1>{html.escape(name)}</h1>{sub}</div></div>'
