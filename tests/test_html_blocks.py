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


def test_facts_and_ranking_escape_and_count() -> None:
    from sava_loyalty.html_blocks import facts_html, ranking_html

    facts = facts_html([("Premio", "<b>Corte</b>"), ("Sellos", "5")])
    assert facts.count('class="sava-fact"') == 2
    assert "&lt;b&gt;Corte&lt;/b&gt;" in facts
    rank = ranking_html([("Ana <x>", "Sellos", "7"), ("Luis", "Sellos", "3")])
    assert rank.count('class="sava-rank-item"') == 2
    assert "<i>1</i>" in rank and "<i>2</i>" in rank
    assert "Ana &lt;x&gt;" in rank
    assert "\n" not in facts + rank


def test_white_business_color_falls_back_to_sava_blue() -> None:
    import theme

    assert theme.chrome_accent("#FFFFFF") == theme.ACCENT
    assert theme.chrome_accent("#B91C1C") == "#B91C1C"
    assert theme.chrome_accent("not-a-color") == theme.ACCENT
    assert "--accent: #2563EB" in theme.css("#FFFFFF")


def test_card_carries_sava_seal_and_numbers_empty_stamps() -> None:
    from sava_loyalty.card import stamp_card_html

    out = stamp_card_html(2, 5, "#2563EB", "Premio", holder="Ana")
    assert 'class="sava-seal"' in out and "SAVA Software" in out
    assert '<div class="sava-stamp" data-state="empty" data-next="1" style="--i:2">3</div>' in out
    assert "Ana" in out


def test_card_marks_only_the_new_filled_stamp() -> None:
    from sava_loyalty.card import stamp_card_html

    html_out = stamp_card_html(3, 5, "#2563EB", "Corte", title="SAVA", holder="Ana", new_index=2)
    assert html_out.count('data-new="1"') == 1
    empty = stamp_card_html(3, 5, "#2563EB", "Corte", new_index=4)  # an empty slot is never "new"
    assert 'data-new="1"' not in empty


def test_business_links_give_customer_counter_and_admin() -> None:
    from sava_loyalty.qr import business_links

    base = "https://sava-fidelizacion.streamlit.app"
    assert business_links(base, "cafe-tres", nfc_enabled=True) == [
        ("Clientes", f"{base}/NFC?n=cafe-tres"),
        ("Mostrador", f"{base}/Mostrador?n=cafe-tres"),
        ("Administración", f"{base}/Admin?n=cafe-tres"),
    ]
    assert business_links(base)[0] == ("Clientes", f"{base}/")
    assert business_links(base, "cafe-tres")[0][1] == f"{base}/?n=cafe-tres"
