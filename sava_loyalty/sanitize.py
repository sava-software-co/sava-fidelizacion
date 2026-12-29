"""Free-text sanitation (names, labels) and spreadsheet-injection guards."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def clean_text(value: str, *, max_len: int = 80) -> str:
    """Strip control chars, collapse whitespace and cap the length."""
    if not isinstance(value, str):
        raise TypeError("Text must be str.")
    no_ctrl = "".join(ch for ch in value if unicodedata.category(ch)[0] != "C" or ch in " \t")
    return re.sub(r"\s+", " ", no_ctrl).strip()[:max_len]


def csv_safe(value: object) -> object:
    """Neutralize cells that a spreadsheet would execute as formulas (CSV export)."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def is_http_url(value: str) -> bool:
    """True for plain http(s) URLs only (blocks javascript:, data:, etc.)."""
    return bool(re.fullmatch(r"https?://[^\s<>\"']+", value.strip(), flags=re.IGNORECASE))


PAYMENT_HOSTS = frozenset({"savasoftware.streamlit.app", "olatata.streamlit.app"})


def is_payment_url(value: str) -> bool:
    """True only for a payment page published by SAVA, over https.

    A business admin can edit this link; any other address could send customers' money elsewhere.
    """
    if not is_http_url(value) or "\\" in value:
        return False
    try:
        parts = urlsplit(value.strip())
        port = parts.port
    except ValueError:
        return False
    return parts.scheme == "https" and parts.netloc.lower() in PAYMENT_HOSTS and port is None


def mask_name(name: str) -> str:
    """First letter plus a fixed mask, so a public page never reveals a full name or its length.

    ``"Ana María"`` -> ``"A•••"``; an empty name gives ``"•••"``.
    """
    first = (name or "").strip()[:1]
    return f"{first.upper()}•••"
