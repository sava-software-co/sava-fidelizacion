"""HTML snippet builders: structure, escaping and clamping."""

from __future__ import annotations

import pytest

from sava_loyalty import html_blocks as b
from sava_loyalty.card import stamp_card_html
from sava_loyalty.colors import ink_for, is_hex_color, rgb_triplet, safe_color
from sava_loyalty.qr import app_base_url, page_link, qr_svg

XSS = '<img src=x onerror=alert(1)>"&'


def _no_raw(html: str) -> None:
    assert "<img src=x" not in html
    assert "onerror=alert(1)>" not in html


def test_format_code_groups_of_three() -> None:
    assert b.format_code("482913") == "482 913"
    assert b.format_code(" 12345 ") == "123 45"


def test_code_html_countdown_and_low_state() -> None:
    ok = b.code_html("482913", 300, 600)
    assert "482 913" in ok and "--pct:50%" in ok and "Vence en 5:00" in ok and "low" not in ok
    low = b.code_html("482913", 45, 600)
    assert "sava-ttl low" in low and "0:45" in low
    clamped = b.code_html("111111", 9999, 600)
    assert "--pct:100%" in clamped
    assert "--pct:0%" in b.code_html("111111", -5, 600)
    assert "--pct:0%" in b.code_html("111111", 10, 0) or "--pct:100%" in b.code_html(
        "111111", 10, 0
    )


def test_person_and_initials_escape() -> None:
    assert b.initials("ana maría pérez") == "AM"
    assert b.initials("") == "?"
    html = b.person_html(XSS, XSS, XSS)
    _no_raw(html)
    assert "sava-chip" in html and "sava-chip" not in b.person_html("Ana", "x")


def test_result_html_ok_and_bad() -> None:
    ok = b.result_html("Listo", "detalle")
    bad = b.result_html("Falló", XSS, ok=False)
    assert "sava-result bad" in bad and "sava-result bad" not in ok
    assert 'role="status"' in ok
    _no_raw(bad)
    assert "<p>" not in b.result_html("Solo título")


def test_reward_banner_and_confetti() -> None:
    html = b.reward_banner_html(XSS, XSS)
    _no_raw(html)
    assert html.count("<i ") == 18
    assert b.confetti_html(0).count("<i ") == 0


def test_steps_kpis_checklist() -> None:
    assert b.steps_html(["a", "b", "c"]).count('class="sava-step"') == 3
    assert "<b>1</b>" in b.steps_html(["a"])
    k = b.kpis_html([("3", XSS), (XSS, "x")])
    _no_raw(k)
    assert k.count('class="sava-kpi"') == 2
    c = b.checklist_html([("A", "h", True), ("B", XSS, False), ("C", "h", False)])
    _no_raw(c)
    assert c.count("done") == 1 and c.count("todo") == 1 and "✓" in c
    assert "todo" not in b.checklist_html([("A", "h", True)])


def test_qr_html_requires_svg_and_escapes_url() -> None:
    svg = qr_svg("https://ejemplo.co/Cliente")
    html = b.qr_html(svg, 'https://x.co/"><script>')
    assert "<script>" not in html and "sava-qr" in html
    with pytest.raises(ValueError, match="SVG"):
        b.qr_html("<div>no</div>", "https://x.co")


def test_qr_helpers() -> None:
    assert app_base_url("https://app.streamlit.app/Admin?x=1") == "https://app.streamlit.app"
    assert app_base_url("http://localhost:8501/") == "http://localhost:8501"
    assert app_base_url("javascript:alert(1)") is None
    assert app_base_url("") is None
    assert page_link("https://a.co/", "/Cliente/") == "https://a.co/Cliente"
    assert qr_svg("https://a.co").startswith("<svg")
    with pytest.raises(ValueError, match="codificar"):
        qr_svg("   ")


def test_colors() -> None:
    assert is_hex_color("#2563eb") and not is_hex_color("2563eb") and not is_hex_color(None)
    assert safe_color("#2563eb") == "#2563EB"
    assert safe_color("red") == "#2563EB" and safe_color(5, "#000000") == "#000000"
    assert rgb_triplet("#FF8000") == (255, 128, 0)
    assert rgb_triplet("bad") == rgb_triplet("#2563EB")
    assert ink_for("#2563EB") == "#FFFFFF"
    assert ink_for("#8B5CF6") == "#FFFFFF"  # bold white on purple is still readable
    assert ink_for("#FBBF24") == "#0B1220"
    assert ink_for("#FFFFFF") == "#0B1220"


def test_card_new_features() -> None:
    html = stamp_card_html(2, 5, "#8B5CF6", "Premio", title="Mi <b>Negocio</b>", holder=XSS)
    _no_raw(html)
    assert "&lt;b&gt;Negocio" in html
    assert 'data-next="1"' in html and html.count('data-state="filled"') == 2
    assert "--pct:40%" in html and 'aria-valuenow="2"' in html
    assert 'data-next="1"' not in stamp_card_html(5, 5, "#8B5CF6", "x")
    assert "--sz:54px" in html
    assert "--sz:42px" in stamp_card_html(0, 15, "#8B5CF6", "x")
    assert "--sz:32px" in stamp_card_html(0, 30, "#8B5CF6", "x")
    assert "#2563EB" in stamp_card_html(0, 5, "not-a-color", "x")
    assert "Tarjeta de fidelización" in stamp_card_html(0, 5, "#2563EB", "x")


# ------------------------------------------------------------------ light theme (0.4.0)
def test_contrast_ratio_and_mix() -> None:
    from sava_loyalty.colors import contrast_ratio, mix

    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0)
    assert contrast_ratio("#2563EB", "#2563EB") == pytest.approx(1.0)
    assert mix("#000000", "#FFFFFF", 0.5) == "#808080"
    assert mix("#2563EB", "#000000", 0) == "#2563EB"
    assert mix("#2563EB", "#000000", 2) == "#000000"  # weight is clamped
    assert mix("#2563EB", "#000000", -1) == "#2563EB"


@pytest.mark.parametrize(
    "color", ["#2563EB", "#8B5CF6", "#F97316", "#10B981", "#EF4444", "#22C55E", "#000000"]
)
def test_readable_accent_always_reaches_aa_on_white(color) -> None:
    from sava_loyalty.colors import contrast_ratio, readable_accent

    accent = readable_accent(color)
    assert contrast_ratio(accent, "#FFFFFF") >= 4.5
    assert ink_for(accent) == "#FFFFFF"


def test_readable_accent_keeps_good_colors_and_falls_back_on_light_ones() -> None:
    from sava_loyalty.colors import readable_accent

    assert readable_accent("#2563eb") == "#2563EB"  # already fine: unchanged
    assert readable_accent("#8B5CF6") not in ("#8B5CF6", "#2563EB")  # deepened, same hue
    assert readable_accent("#FFFFFF") == "#2563EB"  # white business color -> SAVA blue
    assert readable_accent("#FBBF24") == "#2563EB"  # yellow -> SAVA blue
    assert readable_accent("not a color") == "#2563EB"
    assert readable_accent("#FFFFFF", fallback="#0B1B3A") == "#0B1B3A"
    assert readable_accent("#8B5CF6", max_darken=0) == "#2563EB"  # no room to deepen


def test_card_has_band_seal_and_readable_accent() -> None:
    html = stamp_card_html(1, 4, "#FFFFFF", "Café", title="Café Uno", holder="Ana")
    assert 'class="sava-card-band"' in html and 'class="sava-seal"' in html
    assert "SAVA Software" in html
    assert "--accent:#2563EB" in html and "#FFFFFF;" not in html.split("--accent-ink")[0]
    assert ">2</div>" in html  # empty stamps show their number
    assert html.count("✓") == 1


def test_seal_html_is_static() -> None:
    from sava_loyalty.card import seal_html

    assert seal_html().count("SAVA") >= 2 and "✓" not in seal_html()


def test_progress_panel_html() -> None:
    html = b.progress_panel_html(XSS, 3, 5, 2, reward_ready=False)
    _no_raw(html)
    assert "<b>3</b>" in html and "<b>2</b>" in html and "<b>5</b>" in html
    assert "Te faltan 2 sellos" in html
    one = b.progress_panel_html("Ana", 4, 5, 1, reward_ready=False)
    assert "Te falta 1 sello" in one
    ready = b.progress_panel_html("Ana", 5, 5, 0, reward_ready=True)
    assert "Reclama tu premio" in ready and "<b>0</b>" in ready
    clamped = b.progress_panel_html("Ana", -1, 0, -3, reward_ready=False)
    assert "<b>1</b><span>Meta" in clamped and "<b>0</b><span>Sellos" in clamped
