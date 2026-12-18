"""Light theme glue: page markers, readable accent, SAVA brand chrome (no Streamlit runtime)."""

from __future__ import annotations

import theme
from sava_loyalty.colors import contrast_ratio
from ui import brand


def test_css_is_light_and_uses_a_readable_accent() -> None:
    css = theme.css("#FFFFFF", hide_sidebar=True)
    assert "--bg: #FFFFFF" in css
    assert "--accent: #2563EB" in css  # white business color never reaches the buttons
    assert "--accent-ink: #FFFFFF" in css
    assert "prefers-reduced-motion" in css and "min-width: 900px" in css
    assert "stSidebarCollapsedControl" in css
    assert "stSidebarCollapsedControl" not in theme.css()


def test_theme_text_colors_pass_aa_on_white() -> None:
    for color in (theme.NAVY, theme.TEXT, theme.MUTED, theme.SUCCESS, theme.accent_for("#FBBF24")):
        assert contrast_ratio(color, theme.BG) >= 4.5


def test_page_marker() -> None:
    assert 'class="sava-page-admin"' in theme.page_marker(theme.PAGE_ADMIN)
    assert 'class="sava-page-staff"' in theme.page_marker(theme.PAGE_STAFF)
    assert 'class="sava-page-customer"' in theme.page_marker("anything-else")


def test_brand_uses_colour_logos_on_white() -> None:
    assert brand.WORDMARK.name == "sava-logo-color.png" and brand.WORDMARK.is_file()
    assert brand.COLIBRI.is_file() and brand.ICON.is_file()
    top = brand.topbar_html("Mostrador <b>")
    assert 'class="sava-topbar"' in top and "data:image/png;base64," in top
    assert "Mostrador &lt;b&gt;" in top and "SAVA Software" in top
    foot = brand.footer_html()
    assert "Hecho por SAVA Software" in foot and brand.LEMA in foot
    assert "Software + IA" not in foot + top
