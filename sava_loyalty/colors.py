"""Tiny color helpers so UI text stays readable on any business color (pure, no Streamlit)."""

from __future__ import annotations

import re

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
DEFAULT_COLOR = "#1D4ED8"
# SAVA's blue until Dec 2026: businesses saved with it follow the new one.
LEGACY_DEFAULT = "#2563EB"
INK_DARK = "#0B1220"
INK_LIGHT = "#FFFFFF"


def is_hex_color(value: object) -> bool:
    """True for ``#RRGGBB`` strings."""
    return isinstance(value, str) and bool(_HEX.match(value))


def safe_color(value: object, fallback: str = DEFAULT_COLOR) -> str:
    """Return ``value`` upper-cased when it is a valid ``#RRGGBB``, else ``fallback``."""
    if not isinstance(value, str) or not is_hex_color(value):
        return fallback
    return DEFAULT_COLOR if value.upper() == LEGACY_DEFAULT else value.upper()


def rgb_triplet(color: str) -> tuple[int, int, int]:
    """``#RRGGBB`` -> (r, g, b). Falls back to the default color when invalid."""
    color = safe_color(color)
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    """WCAG relative luminance in [0, 1]."""
    r, g, b = rgb_triplet(color)
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


MIN_WHITE_CONTRAST = 3.0  # WCAG minimum for large / bold text; our buttons and stamps are bold


def ink_for(color: str) -> str:
    """White text unless it would be hard to read on ``color`` (then near-black)."""
    contrast_white = 1.05 / (relative_luminance(color) + 0.05)
    return INK_LIGHT if contrast_white >= MIN_WHITE_CONTRAST else INK_DARK


GRAPHITE = "#1E232B"


def on_dark(color: str) -> str:
    """``color`` lightened just enough to read as text on SAVA's graphite card (WCAG AA, 4.5)."""
    r, g, b = rgb_triplet(color)
    floor = 4.5 * (relative_luminance(GRAPHITE) + 0.05) - 0.05
    for _ in range(40):
        if relative_luminance(f"#{r:02X}{g:02X}{b:02X}") >= floor:
            break
        r, g, b = (c + max(1, round((255 - c) * 0.08)) if c < 255 else 255 for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"
