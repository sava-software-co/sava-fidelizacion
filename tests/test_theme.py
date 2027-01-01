"""SAVA brand chrome on the white theme (no Streamlit runtime)."""

from __future__ import annotations

import theme
from ui import brand


def test_css_is_light_and_never_paints_a_white_accent_on_buttons() -> None:
    css = theme.css("#FFFFFF", hide_sidebar=True)
    assert "#FFFFFF" in css
    assert theme.chrome_accent("#FFFFFF") == "#1D4ED8"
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
    assert foot.count("Da clic aquí</span></a>") == 2 and foot.count('target="_blank"') == 3
    assert "app/static/sava-logo-color.png" in foot  # dark logo: the card is white


def test_brand_card_wears_the_colors_of_the_business() -> None:
    css = theme.css("#7C2D12")
    card = css[css.index(".sava-brandcard {") :].split("}")[0]
    assert "background: #fff" in card and "var(--accent-rgb)" in card and "#0D1117" not in card
    wa = css[css.index(".sava-footer-links a.sava-btn.wa {") :].split("}")[0]
    assert "rgb(var(--accent-rgb))" in wa and "var(--accent-ink)" in wa
    assert "#6D28D9" not in css and "__WA_ICON__" not in css and "__IG_ICON__" not in css


def test_brand_card_takes_a_readable_tone_of_the_business_color() -> None:
    from sava_loyalty.colors import GRAPHITE, on_dark, relative_luminance

    assert "--accent-dark: #22C55E" in theme.css()  # SAVA itself: green accent
    for color in ("#7C2D12", "#000000", "#1A2BE0", "#F2B72E"):
        tone = on_dark(color)
        assert (relative_luminance(tone) + 0.05) / (relative_luminance(GRAPHITE) + 0.05) >= 4.5
        assert f"--accent-dark: {tone}" in theme.css(color)
    assert on_dark("#F2B72E") == "#F2B72E"  # already readable: untouched


def test_palette_and_type_follow_the_sava_website() -> None:
    css = theme.css()
    assert theme.NAVY == "#0D1117" and theme.ACCENT == "#1D4ED8"
    assert "app/static/inter-latin.woff2" in css and "Poppins" not in css
    assert "fonts.googleapis" not in css  # no third-party request before the first paint
    assert "#0D1117" in css and "#1E232B" in css and "#0B1F44" not in css
    assert "html { font-size: 17.5px; }" in css


def test_layout_is_symmetric_and_centered() -> None:
    css = theme.css()
    assert "symmetry: everything centered" in css
    assert '[data-testid="stTabs"] [role="tablist"] { justify-content: center; }' in css
    assert "text-align: left; padding: 26px" not in css  # hero is centered on computers too


def test_brand_uses_the_dark_company_logo() -> None:
    from PIL import Image

    logo = Image.open(brand.WORDMARK).convert("RGBA")
    opaque = [p for p in logo.resize((90, 30)).getdata() if p[3] > 200]
    blue_heavy = sum(1 for r, g, b, _ in opaque if b - r > 120)
    assert blue_heavy / len(opaque) < 0.05  # no bright-blue bird: the logo is graphite


def test_streamlit_chrome_is_hidden():
    css = theme.css("#1D4ED8")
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
    css = theme.css("#1D4ED8")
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
    assert "sava-press" in page and '.st-key-viewswitch button[aria-checked="true"]' in page


def test_sava_uses_the_client_layout_in_its_own_palette() -> None:
    own, client = theme.css(), theme.css("#7C2D12")
    assert "--deep: #0D1117; --deep-2: #1E232B; --tone: #1D4ED8;" in own
    assert 'img[src*="sava-logo-blanco"]' in own and "sava-logo-blanco" not in client


def test_client_pages_carry_only_the_business_brand() -> None:
    for logo in ("data:image/png;base64,AA", None):
        bar = brand.client_bar_html("Café <b>Uno", logo, "Mostrador")
        hero = brand.hero_html("Café <b>Uno", logo, bird_fallback=False)
        assert "SAVA" not in bar + hero and "sava-logo" not in bar + hero and "<b>Uno" not in hero
        assert "Café &lt;b&gt;Uno" in bar and "Café &lt;b&gt;Uno" in hero
    assert brand.initials("Café Uno Dos") == "CU" and brand.initials(" ") == "·"
    assert "--deep" in theme.css("#D3A840")
