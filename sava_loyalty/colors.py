"""Tiny color helpers so UI text stays readable on any business color (pure, no Streamlit)."""

from __future__ import annotations

import re

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
DEFAULT_COLOR = "#2563EB"
INK_DARK = "#0B1220"
INK_LIGHT = "#FFFFFF"


def is_hex_color(value: object) -> bool:
    """True for ``#RRGGBB`` strings."""
    return isinstance(value, str) and bool(_HEX.match(value))


def safe_color(value: object, fallback: str = DEFAULT_COLOR) -> str:
    """Return ``value`` upper-cased when it is a valid ``#RRGGBB``, else ``fallback``."""
    return value.upper() if isinstance(value, str) and is_hex_color(value) else fallback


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
