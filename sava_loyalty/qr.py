"""QR code and link helpers for the customer and NFC pages (pure, no Streamlit)."""

from __future__ import annotations

import io
from urllib.parse import urlsplit

import segno

from .sanitize import is_http_url

# Streamlit serves each file in ``pages/`` under the lower-cased name without the order prefix
# in the sidebar, but the URL path keeps the original capitalization of the page title.
CUSTOMER_PATH = "Cliente"
NFC_PATH = "NFC"


def app_base_url(current_url: str) -> str | None:
    """Scheme + host (+ port) of ``current_url`` when it is a valid http(s) URL, else ``None``."""
    if not is_http_url(current_url):
        return None
    parts = urlsplit(current_url.strip())
    return f"{parts.scheme}://{parts.netloc}"


def page_link(base_url: str, path: str) -> str:
    """``https://host`` + ``Cliente`` -> ``https://host/Cliente``."""
    return f"{base_url.rstrip('/')}/{path.strip('/')}"


def qr_svg(data: str, *, scale: int = 8, dark: str = "#0B1220") -> str:
    """Render ``data`` as an inline SVG QR code (no external files, quiet zone included)."""
    if not data.strip():
        raise ValueError("No hay nada que codificar.")
    buffer = io.BytesIO()
    segno.make(data, error="m").save(
        buffer, kind="svg", scale=scale, border=2, dark=dark, light="#FFFFFF", xmldecl=False
    )
    return buffer.getvalue().decode("utf-8")
