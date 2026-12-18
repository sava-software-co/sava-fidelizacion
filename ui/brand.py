"""SAVA brand constants and small HTML builders shared by every page (no business logic)."""

from __future__ import annotations

import base64
import html
from pathlib import Path

from sava_loyalty.sanitize import is_http_url

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

LEMA = "SAVA lleva la tecnología a tu negocio para hacerlo crecer"
WHATSAPP_URL = "https://wa.me/573222074527"  # [DECISIÓN PENDIENTE DEL AUTOR: confirmar número]
INSTAGRAM_URL = "https://www.instagram.com/savasoftware/"  # [DECISIÓN PENDIENTE DEL AUTOR]

# Light theme: colour artwork on white pages (the white cutouts stay for dark surfaces).
COLIBRI = ASSETS / "sava-colibri-azul.png"
WORDMARK = ASSETS / "sava-logo-color.png"
ICON = ASSETS / "sava-icon.png"
PROGRAM = "Programa de fidelización"


def data_uri(path: str | Path) -> str | None:
    """``data:`` URI of a local image (or the URL itself when it is plain http/https)."""
    text = str(path)
    if is_http_url(text):
        return text
    file = Path(text) if Path(text).is_absolute() else ROOT / text
    if not file.is_file():
        return None
    mime = "image/png" if file.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(file.read_bytes()).decode()}"


def topbar_html(label: str = "Fidelización") -> str:
    """SAVA seal on top of every page: colour wordmark, program name and the green chip."""
    mark = data_uri(WORDMARK)
    img = f'<img src="{mark}" alt="SAVA Software">' if mark else "<b>SAVA</b>"
    return (
        '<div class="sava-topbar">'
        f'<div class="sava-topbar-brand">{img}'
        f'<span class="sava-topbar-name">{PROGRAM}<small>por SAVA Software</small></span></div>'
        f'<span class="sava-etiqueta">{html.escape(label)}</span>'
        "</div>"
    )


def footer_html() -> str:
    """Footer: SAVA wordmark, lema and WhatsApp / Instagram buttons (single line, no blank lines)."""
    mark = data_uri(WORDMARK)
    img = f'<img class="sava-wordmark" src="{mark}" alt="SAVA Software">' if mark else ""
    return (
        '<div class="sava-footer">'
        f'<div class="sava-footer-mark">{img}'
        '<div class="sava-footer-by">Hecho por SAVA Software</div></div>'
        f'<div class="sava-footer-lema">{html.escape(LEMA)}</div>'
        '<div class="sava-footer-links">'
        f'<a class="sava-btn wa" href="{WHATSAPP_URL}" target="_blank" rel="noopener noreferrer">'
        "WhatsApp</a>"
        f'<a class="sava-btn ig" href="{INSTAGRAM_URL}" target="_blank" rel="noopener noreferrer">'
        "Instagram</a>"
        "</div></div>"
    )


def hero_html(
    name: str, logo_uri: str | None, tagline: str = "", *, eyebrow: str = "", bird_fallback: bool
) -> str:
    """Centered header with the business logo (or the SAVA hummingbird as fallback)."""
    if logo_uri:
        img = f'<img src="{html.escape(logo_uri)}" alt="logo">'
    elif bird_fallback and (bird := data_uri(COLIBRI)):
        img = f'<img class="sava-bird" src="{bird}" alt="SAVA">'
    else:
        img = ""
    chip = f'<div class="sava-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    sub = f"<p>{html.escape(tagline)}</p>" if tagline else ""
    logo = f'<div class="sava-hero-logo">{img}</div>' if img else ""
    return f'<div class="sava-hero">{chip}{logo}<h1>{html.escape(name)}</h1>{sub}</div>'
