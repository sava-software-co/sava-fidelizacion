"""SAVA brand chrome on the white theme (no Streamlit runtime)."""

from __future__ import annotations

import theme
from ui import brand


def test_css_is_light_and_never_paints_a_white_accent_on_buttons() -> None:
    css = theme.css("#FFFFFF", hide_sidebar=True)
    assert "#FFFFFF" in css
    assert theme.chrome_accent("#FFFFFF") == "#2563EB"
    assert ".st-key-codebox" in css and ".st-key-refreshbar" in css


def test_brand_uses_colour_logos_on_white() -> None:
    assert brand.WORDMARK.name == "sava-logo-color.png" and brand.WORDMARK.is_file()
    assert brand.COLIBRI.is_file() and brand.COLIBRI_AZUL.is_file() and brand.ICON.is_file()
    top = brand.topbar_html("Mostrador <b>")
    assert 'class="sava-topbar"' in top and "app/static/sava-logo-color.png" in top
    assert "Mostrador &lt;b&gt;" in top
    foot = brand.footer_html()
    assert "SAVA Software" in foot and brand.LEMA in foot
    assert "Software + IA" not in foot + top


def test_palette_and_type_follow_the_sava_website() -> None:
    css = theme.css()
    assert theme.NAVY == "#0D1117" and theme.ACCENT == "#2563EB"
    assert "family=Inter" in css and "Poppins" not in css
    assert "#0D1117" in css and "#1E232B" in css and "#0B1F44" not in css
    assert "html { font-size: 17.5px; }" in css


def test_layout_is_symmetric_and_centered() -> None:
    css = theme.css()
    assert "symmetry: everything centered" in css
    assert '[data-testid="stTabs"] [role="tablist"] { justify-content: center; }' in css
    assert "text-align: left; padding: 26px" not in css  # hero is centered on computers too


def test_brand_uses_the_dark_company_logo_and_a_small_footer() -> None:
    from PIL import Image

    logo = Image.open(brand.WORDMARK).convert("RGBA")
    opaque = [p for p in logo.resize((90, 30)).getdata() if p[3] > 200]
    blue_heavy = sum(1 for r, g, b, _ in opaque if b - r > 120)
    assert blue_heavy / len(opaque) < 0.05  # no bright-blue bird: the logo is graphite
    assert "img.sava-wordmark { height: 26px;" in theme.css("#2563EB")


def test_streamlit_chrome_is_hidden():
    css = theme.css("#2563EB")
    for sel in (
        'header[data-testid="stHeader"]',
        '[data-testid="stToolbar"]',
        '[data-testid="stMainMenu"]',
        '[data-testid="stAppDeployButton"]',
        '[data-testid="stStatusWidget"]',
        '[class*="viewerBadge"]',
    ):
        assert sel in css
    assert "display: none !important" in css


def test_ui_is_zoomed_out_but_readable():
    css = theme.css("#2563EB")
    assert "zoom: .85;" in css
    assert "html { font-size: 17.5px; }" in css  # 17.5 x .85 = 14.9px on screen
    assert "font-size: 19px;" in css  # inputs stay >= 16px on screen (no iOS auto-zoom)


def test_slogan_capitalizes_every_word():
    assert all(word[0].isupper() for word in brand.LEMA.split())


def test_image_src_serves_brand_files_statically_and_guards_paths(tmp_path) -> None:
    from ui import brand

    assert brand.image_src(brand.ICON) == "app/static/sava-icon.png"
    assert brand.image_src("assets/sava-icon.png") == "app/static/sava-icon.png"  # old data rows
    assert brand.image_src("https://example.com/logo.png") == "https://example.com/logo.png"
    assert brand.image_src("../../etc/passwd") is None
    assert brand.image_src(tmp_path / "x.png") is None
    upload = brand.ASSETS / "uploads" / "zz-test-logo.png"
    upload.parent.mkdir(parents=True, exist_ok=True)
    upload.write_bytes(brand.ICON.read_bytes())
    try:
        assert brand.image_src(upload).startswith("data:image/png;base64,")
    finally:
        upload.unlink()


def test_business_color_reaches_buttons_and_page() -> None:
    page = theme.css("#16A34A")
    assert "--accent: #16A34A" in page and "22, 163, 74" in page
    assert "sava-press" in page and "segmented_controlActive" in page
