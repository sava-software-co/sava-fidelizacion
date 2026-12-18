"""Colombian mobile numbers, normalized to E.164 (+57 followed by 10 digits starting with 3)."""

from __future__ import annotations

import re


class InvalidPhoneError(ValueError):
    """Raised when a number is not a valid Colombian mobile."""


_MOBILE = re.compile(r"3\d{9}")


def normalize_phone(raw: str) -> str:
    """Return ``+57XXXXXXXXXX`` or raise ``InvalidPhoneError``. Landlines and foreign numbers are rejected."""
    if not isinstance(raw, str):
        raise InvalidPhoneError("Número inválido.")
    text = raw.strip()
    has_plus = text.startswith("+")
    digits = re.sub(r"[\s().\-]", "", text.lstrip("+"))
    if not digits.isdigit():
        raise InvalidPhoneError("El número solo puede tener dígitos, espacios o guiones.")
    if digits.startswith("0057"):
        digits = digits[2:]
        has_plus = True
    if (has_plus or len(digits) == 12) and digits.startswith("57"):
        digits = digits[2:]
    if not _MOBILE.fullmatch(digits):
        raise InvalidPhoneError("Ingresa un celular colombiano de 10 dígitos que empiece por 3.")
    return f"+57{digits}"


def format_phone(phone_e164: str) -> str:
    """``+573001234567`` -> ``300 123 4567`` for display."""
    d = normalize_phone(phone_e164)[3:]
    return f"{d[:3]} {d[3:6]} {d[6:]}"


def mask_phone(phone_e164: str) -> str:
    """``+573001234567`` -> ``300 *** 4567`` (used where the number must not be fully shown)."""
    d = normalize_phone(phone_e164)[3:]
    return f"{d[:3]} *** {d[6:]}"
