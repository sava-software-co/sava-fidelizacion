"""QR code and link helpers for the customer and NFC pages (pure, no Streamlit)."""

from __future__ import annotations

import io
from urllib.parse import urlencode, urlsplit

import segno

from .sanitize import is_http_url

# The customer card lives on the landing page (``/``); the old ``/Cliente`` address redirects
# there. Streamlit serves other pages under their title, e.g. ``/NFC``.
CUSTOMER_PATH = ""
NFC_PATH = "NFC"
MOSTRADOR_PATH = "Mostrador"
ADMIN_PATH = "Admin"


def app_base_url(current_url: str) -> str | None:
    """Scheme + host (+ port) of ``current_url`` when it is a valid http(s) URL, else ``None``."""
    if not is_http_url(current_url):
        return None
    parts = urlsplit(current_url.strip())
    return f"{parts.scheme}://{parts.netloc}"


def page_link(base_url: str, path: str, tenant_slug: str = "") -> str:
    """``https://host`` + ``Cliente`` -> ``https://host/Cliente`` (``?n=<slug>`` per business)."""
    url = f"{base_url.rstrip('/')}/{path.strip('/')}"
    return f"{url}?{urlencode({'n': tenant_slug})}" if tenant_slug else url


def business_link(base_url: str, tenant_slug: str = "") -> str:
    """The one link of a business (QR and NFC tag): customers, counter and admin all start here.

    The app opens on one screen with a selector at the top; counter and admin ask for their PIN.
    Older addresses (``/NFC``, ``/Mostrador``, ``/Admin``, ``/Cliente``) still work.
    """
    return page_link(base_url, CUSTOMER_PATH, tenant_slug)


def qr_svg(data: str, *, scale: int = 8, dark: str = "#0B1220") -> str:
    """Render ``data`` as an inline SVG QR code (no external files, quiet zone included)."""
    if not data.strip():
        raise ValueError("No hay nada que codificar.")
    buffer = io.BytesIO()
    segno.make(data, error="m").save(
        buffer, kind="svg", scale=scale, border=2, dark=dark, light="#FFFFFF", xmldecl=False
    )
    return buffer.getvalue().decode("utf-8")
