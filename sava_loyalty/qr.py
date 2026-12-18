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


def business_links(
    base_url: str, tenant_slug: str = "", *, nfc_enabled: bool = False
) -> list[tuple[str, str]]:
    """The three links of one business (customers, counter, admin), e.g. for its NFC tags.

    Customers land on the NFC page when the business has NFC, else on the landing page.
    """
    customer = NFC_PATH if nfc_enabled else CUSTOMER_PATH
    return [
        ("Clientes", page_link(base_url, customer, tenant_slug)),
        ("Mostrador", page_link(base_url, MOSTRADOR_PATH, tenant_slug)),
        ("Administración", page_link(base_url, ADMIN_PATH, tenant_slug)),
    ]


def qr_svg(data: str, *, scale: int = 8, dark: str = "#0B1220") -> str:
    """Render ``data`` as an inline SVG QR code (no external files, quiet zone included)."""
    if not data.strip():
        raise ValueError("No hay nada que codificar.")
    buffer = io.BytesIO()
    segno.make(data, error="m").save(
        buffer, kind="svg", scale=scale, border=2, dark=dark, light="#FFFFFF", xmldecl=False
    )
    return buffer.getvalue().decode("utf-8")
