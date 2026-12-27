"""Customer screen helpers: quick actions and the tap-through guide."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from sava_loyalty import guide
from sava_loyalty import html_blocks as blocks
from sava_loyalty.html_blocks import bullets_html, quick_actions_html
from sava_loyalty.models import Business, Customer, LoyaltyRule
from sava_loyalty.points import tier_progress
from sava_loyalty.services import Progress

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


# --------------------------------------------------------------------------- customer portal
POINTS = {"rule_type": "points", "cop_per_point": 1000, "tiers": "50|Café gratis;120|Almuerzo"}
PAY = "https://savasoftware.streamlit.app/~/+/app/static/pagar.html"


def _progress(rule: LoyaltyRule, earned: int) -> Progress:
    customer = Customer(
        id="c", name="Ana Pérez", phone_e164="3001234567", created_at=T0, data_consent=False
    )
    need = rule.stamps_required
    return Progress(
        customer=customer,
        rule=rule,
        valid_stamps=earned,
        stamps_required=need,
        remaining=max(need - earned, 0),
        reward_available=earned >= need,
        rewards_available=earned // need,
        next_expiry=None,
        tiers=tier_progress(earned, rule.tier_list) if rule.is_points else (),
    )


@pytest.mark.parametrize(
    ("whatsapp", "pay", "keys"),
    [
        ("", "", ["tarjeta", "como", "preguntas"]),
        ("3222074527", "", ["tarjeta", "whatsapp", "como", "preguntas"]),
        ("", PAY, ["tarjeta", "pagar", "como", "preguntas"]),
        ("3222074527", PAY, ["tarjeta", "pagar", "whatsapp", "como", "preguntas"]),
    ],
)
def test_portal_tiles_fit_one_compact_row(whatsapp, pay, keys) -> None:
    tiles = guide.portal_tiles(Business(id="b", name="Café", whatsapp=whatsapp, payment_url=pay))
    assert [t.key for t in tiles] == keys
    assert len(tiles) <= guide.MAX_TILES
    assert all(len(t.title) <= 10 for t in tiles)  # short labels fit a ~390 px phone row
    inside = [t.url for t in tiles if t.url.startswith("#")]
    assert all(u[1:] in guide.ANCHORS for u in inside)


def test_promise_per_rule_type() -> None:
    assert guide.promise(None) == ""
    assert guide.promise(_rule()) == "Junta 5 sellos y gana: Corte gratis"
    assert guide.promise(_rule(**POINTS)).endswith("desde 50 puntos")


def test_earn_steps_follow_the_rule() -> None:
    visit = guide.earn_steps(_rule())
    assert [s.title for s in visit] == ["Visítanos", "Escribe tu código", "Gana tu premio"]
    assert visit[2].detail == "Con 5 sellos: Corte gratis."
    purchase = guide.earn_steps(_rule(rule_type="purchase", min_purchase_cop=30_000))
    assert purchase[0] == guide.Step("Compra", "Desde $30.000 suma 1 sello.")
    points = guide.earn_steps(_rule(**POINTS))
    assert points[0].detail == "Cada $1.000 suma 1 punto."
    assert points[2] == guide.Step("Canjea tu premio", "Desde 50 puntos.")
    assert "pronto" in guide.earn_steps(None)[0].detail


def test_steps_done_and_next_reward_for_stamps() -> None:
    rule = _rule()
    assert guide.steps_done(None) == 0
    assert guide.steps_done(_progress(rule, 0)) == 0
    assert guide.steps_done(_progress(rule, 3)) == 2
    assert guide.steps_done(_progress(rule, 5)) == 3
    three = guide.next_reward(_progress(rule, 3))
    assert three == guide.Nudge(
        "Te faltan 2 sellos", "Para Corte gratis. Llevas 3 de 5.", 60, False
    )
    assert guide.next_reward(_progress(rule, 4)).headline == "¡Solo te falta 1 sello!"
    ready = guide.next_reward(_progress(rule, 6))
    assert ready.ready and ready.percent == 100 and "Corte gratis" in ready.detail


def test_next_reward_for_points() -> None:
    rule = _rule(**POINTS)
    first = guide.next_reward(_progress(rule, 1))
    assert first.headline == "Te faltan 49 puntos" and first.detail.endswith("Tienes 1 punto.")
    mid = guide.next_reward(_progress(rule, 119))
    assert mid == guide.Nudge(
        "¡Solo te falta 1 punto!", "Para Almuerzo. Tienes 119 puntos.", 99, False
    )
    assert guide.next_reward(_progress(rule, 200)).ready
    assert guide.steps_done(_progress(rule, 60)) == 3


def test_prizes_with_and_without_the_card() -> None:
    assert guide.prizes(None) == []
    rule = _rule()
    assert guide.prizes(rule) == [guide.Prize("Corte gratis", "5 sellos")]
    open_card = guide.prizes(rule, _progress(rule, 2))[0]
    assert (open_card.status, open_card.percent, open_card.ready) == ("Te faltan 3", 40, False)
    assert guide.prizes(rule, _progress(rule, 5))[0].status == "¡Listo para pedir!"
    points = _rule(**POINTS)
    assert [p.cost for p in guide.prizes(points)] == ["50 puntos", "120 puntos"]
    mine = guide.prizes(points, _progress(points, 60))
    assert [p.status for p in mine] == ["¡Listo para canjear!", "Te faltan 60"]
    assert [p.ready for p in mine] == [True, False]


def test_faq_keeps_two_or_three_questions_written_for_the_program() -> None:
    cafe = Business(id="b", name="Café <Ana>", code_ttl_minutes=1)
    plain = dict(guide.faq(None, cafe))
    assert list(plain) == ["¿Cómo sumo?", "¿Qué datos guardan?"]  # no rule yet: 2 questions
    assert "dura 1 minuto y sirve una sola vez" in plain["¿Cómo sumo?"]
    assert "Café <Ana>" in plain["¿Qué datos guardan?"]  # plain text: the UI escapes it
    assert "Ley 1581" in plain["¿Qué datos guardan?"]
    visit = dict(guide.faq(_rule(stamp_expiry_days=90), Business(id="b", name="Café")))
    assert list(visit) == ["¿Cómo sumo?", "¿Cómo reclamo mi premio?", "¿Qué datos guardan?"]
    assert "te entregan Corte gratis" in visit["¿Cómo reclamo mi premio?"]
    assert "Cada sello dura 90 días desde que lo sumas." in visit["¿Cómo reclamo mi premio?"]
    assert "10 minutos" in visit["¿Cómo sumo?"]
    points = dict(guide.faq(_rule(stamp_expiry_days=30, **POINTS), Business(id="b", name="C")))
    assert "se descuentan esos puntos" in points["¿Cómo reclamo mi premio?"]
    assert "los más antiguos se usan primero" in points["¿Cómo reclamo mi premio?"]
    assert "dura" not in dict(guide.faq(_rule(), cafe))["¿Cómo reclamo mi premio?"]
    for rule in (None, _rule(), _rule(stamp_expiry_days=9), _rule(**POINTS)):
        items = guide.faq(rule, cafe)
        assert guide.MIN_FAQ <= len(items) <= guide.MAX_FAQ
        assert all("Café" not in q for q, _ in items)  # questions are fixed (expander labels)


def test_portal_blocks_escape_and_mark_state() -> None:
    tiles = quick_actions_html(
        [("tarjeta", "Ver <mi>", "x", "#mi-tarjeta"), ("pagar", "Pagar", "y", PAY)]
    )
    inner, outer = tiles.split("</a>")[:2]
    assert 'href="#mi-tarjeta"' in inner and "_blank" not in inner and 'data-in="1"' in inner
    assert 'target="_blank" rel="noopener noreferrer"' in outer and 'data-in="0"' in outer
    assert "Ver &lt;mi&gt;" in tiles
    assert blocks.anchor_html("mi-tarjeta") == '<div class="sava-anchor" id="mi-tarjeta"></div>'
    flow = blocks.flow_html([("A<", "a"), ("B", "b"), ("C", "c")], 1)
    assert flow.count('data-state="done"') == 1 and flow.count('data-state="now"') == 1
    assert "A&lt;" in flow and "--pct:33%" in flow and "<i>✓</i>" in flow and "<i>3</i>" in flow
    assert 'data-state="now"' not in blocks.flow_html([("A", "a")], 5)
    nudge = blocks.next_reward_html("Hola <x>", "Te faltan 2", "Para <b>", 140)
    assert "Hola &lt;x&gt;" in nudge and "Para &lt;b&gt;" in nudge and "--pct:100%" in nudge
    assert "sava-nudge-hi" not in blocks.next_reward_html("", "h", "d", -5)
    cards = blocks.prizes_html(
        [("Corte <1>", "5 sellos", "", None, False), ("B", "c", "Ok", 50, True)]
    )
    assert "Corte &lt;1&gt;" in cards and cards.count("sava-prize-bar") == 1
    assert 'data-ready="1"' in cards and "sava-prize-status" in cards
    assert blocks.prizes_html([]) == ""
    assert blocks.answer_html("a <b>") == '<p class="sava-faq-a">a &lt;b&gt;</p>'
