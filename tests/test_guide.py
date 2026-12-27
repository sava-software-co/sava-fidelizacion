"""Customer screen helpers: quick actions and the tap-through guide."""

from __future__ import annotations

from datetime import UTC, datetime

from sava_loyalty import guide
from sava_loyalty.html_blocks import bullets_html, quick_actions_html
from sava_loyalty.models import Business, LoyaltyRule

T0 = datetime(2026, 12, 1, tzinfo=UTC)


def _rule(**kw) -> LoyaltyRule:
    base = {
        "id": "r",
        "business_id": "b",
        "version": 1,
        "created_at": T0,
        "rule_type": "visit",
        "stamps_required": 5,
        "reward_description": "Corte gratis",
    }
    base.update(kw)
    return LoyaltyRule(**base)


def test_quick_actions_only_what_is_configured() -> None:
    assert guide.quick_actions(Business(id="b", name="Café")) == []
    full = Business(
        id="b",
        name="Café & Co",
        whatsapp="3222074527",
        payment_url="https://savasoftware.streamlit.app/~/+/app/static/pagar.html",
    )
    keys = [a.key for a in guide.quick_actions(full)]
    assert keys == ["pagar", "whatsapp"]
    wa = guide.quick_actions(full)[1].url
    assert wa.startswith("https://wa.me/573222074527?text=") and "Caf%C3%A9%20%26%20Co" in wa


def test_quick_actions_html_escapes() -> None:
    html = quick_actions_html([("pagar", "Pagar <b>", "x", "https://a.co/?a=1&b=2")])
    assert "Pagar &lt;b&gt;" in html and "a=1&amp;b=2" in html
    assert 'rel="noopener noreferrer"' in html
    assert quick_actions_html([]) == ""
    assert bullets_html(["<i>"]) == '<ul class="sava-bullets"><li>&lt;i&gt;</li></ul>'


def test_guide_for_each_rule_type() -> None:
    none = guide.how_it_works(None, "Café")
    assert list(none) == list(guide.TOPICS) and "preparando" in none["Cómo sumo"][0]
    visit = guide.how_it_works(_rule(stamp_expiry_days=90), "Café")
    assert visit["Cómo sumo"][0] == "Cada visita suma un sello."
    assert "Con 5 sellos ganas: Corte gratis." in visit["Mis premios"]
    assert "Tus sellos duran 90 días." in visit["Mis premios"]
    purchase = guide.how_it_works(_rule(rule_type="purchase", min_purchase_cop=50_000), "Café")
    assert "$50.000" in purchase["Cómo sumo"][0]
    points = guide.how_it_works(
        _rule(
            rule_type="points",
            cop_per_point=1000,
            tiers="50|Café gratis;120|Almuerzo",
            min_purchase_cop=10_000,
        ),
        "Café",
    )
    assert points["Cómo sumo"][0] == "Cada $1.000 de compra suma 1 punto."
    assert "Compra mínima para sumar: $10.000." in points["Cómo sumo"]
    assert points["Mis premios"][:2] == ["50 puntos: Café gratis.", "120 puntos: Almuerzo."]
    assert "Café" in points["Mis datos"][1]
