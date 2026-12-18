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


# ---------------------------------------------------------------- light theme helpers
PAGE_BG = "#FFFFFF"
SAVA_NAVY = "#0B1B3A"
MIN_UI_CONTRAST = 4.5  # WCAG AA for normal text: white button labels on the accent


def contrast_ratio(first: str, second: str) -> float:
    """WCAG contrast ratio between two colors, from 1.0 (same) to 21.0 (black on white)."""
    a, b = relative_luminance(first), relative_luminance(second)
    light, dark = max(a, b), min(a, b)
    return (light + 0.05) / (dark + 0.05)


def mix(color: str, other: str, weight: float) -> str:
    """Blend ``weight`` (0..1) of ``other`` into ``color``; returns ``#RRGGBB``."""
    weight = max(0.0, min(1.0, weight))
    c1, c2 = rgb_triplet(color), rgb_triplet(other)
    r, g, b = (round(x * (1 - weight) + y * weight) for x, y in zip(c1, c2, strict=True))
    return f"#{r:02X}{g:02X}{b:02X}"


def readable_accent(
    color: object,
    background: str = PAGE_BG,
    *,
    min_ratio: float = MIN_UI_CONTRAST,
    max_darken: float = 0.4,
    fallback: str = DEFAULT_COLOR,
) -> str:
    """Business color usable for buttons/tabs/stamps on a light page.

    Keeps the color when white text on it (and the shape on ``background``) reaches
    ``min_ratio``. Otherwise deepens it toward SAVA navy, up to ``max_darken``, to keep the hue;
    very light colors (white, yellow, pastel) fall back to SAVA blue.
    """
    base = safe_color(color, fallback)
    steps = round(max(0.0, max_darken) * 10)
    for step in range(steps + 1):
        candidate = mix(base, SAVA_NAVY, step / 10)
        if min(contrast_ratio(candidate, INK_LIGHT), contrast_ratio(candidate, background)) >= (
            min_ratio
        ):
            return candidate
    return fallback
