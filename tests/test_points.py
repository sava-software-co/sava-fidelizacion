"""Points per purchase with tiered rewards."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from sava_loyalty import points as pts
from sava_loyalty.models import Business, LoyaltyRule
from sava_loyalty.repository import ExcelRepository
from sava_loyalty.services import LoyaltyService

from .conftest import PEPPER, STAFF_PIN, FrozenClock

PHONE = "3001234567"
T0 = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)
TIERS = "50|Café gratis;120|Almuerzo gratis;300|Bono de $30.000"


@pytest.fixture
def cafe(service: LoyaltyService) -> LoyaltyService:
    business = Business(id="b3", name="Café Test")
    service.save_business(business)
    service.create_rule(
        business,
        rule_type="points",
        stamps_required=1,
        reward_description="x",
        cop_per_point=1000,
        tiers=TIERS,
        min_hours_between_stamps=0,
        stamp_expiry_days=90,
    )
    service.register_customer("Ana Pérez", PHONE, True)
    return service


def _buy(svc: LoyaltyService, amount: int):
    plain, _ = svc.generate_auth_code("Caja", amount)
    return svc.register_stamp(PHONE, plain)


# ------------------------------------------------------------------ pure helpers
def test_points_for_drops_fractions() -> None:
    assert pts.points_for(25_900, 1000) == 25
    assert pts.points_for(999, 1000) == 0
    assert pts.points_for(None, 1000) == 0
    assert pts.points_for(5000, 0) == 0


def test_tiers_round_trip_and_cleaning() -> None:
    tiers = pts.parse_tiers(" 50|Café ; 120|Almuerzo|grande ;")
    assert [t.points for t in tiers] == [50, 120]
    assert tiers[1].reward == "Almuerzo grande"  # separators never leak into the text
    assert pts.parse_tiers(pts.format_tiers(tiers)) == tiers


@pytest.mark.parametrize(
    "pairs",
    [
        [],
        [(10, "  ")],
        [(50, "a"), (40, "b")],
        [(50, "a"), (50, "b")],
        [(0, "a")],
        [(True, "a")],
        [(1, "a"), (2, "b"), (3, "c"), (4, "d")],
        [(pts.MAX_TIER_POINTS + 1, "a")],
    ],
)
def test_bad_tiers_are_refused(pairs) -> None:
    with pytest.raises(ValueError):
        pts.make_tiers(pairs)


def test_parse_rejects_text_cost() -> None:
    with pytest.raises(ValueError):
        pts.parse_tiers("muchos|Café")


def test_replay_spends_oldest_points_first_and_expires() -> None:
    earned = [(T0, "a", 40), (T0 + timedelta(days=30), "b", 40)]
    spent = [(T0 + timedelta(days=31), "r", 50)]  # takes 40 from "a" and 10 from "b"
    bal = pts.replay_balance(earned, spent, T0 + timedelta(days=40), expiry_days=60)
    assert bal.balance == 30
    assert bal.next_expiry == T0 + timedelta(days=90)
    # "b" expires at day 90 (boundary counts as expired)
    assert pts.replay_balance(earned, spent, T0 + timedelta(days=90), 60).balance == 0


def test_replay_never_spends_expired_or_future_points() -> None:
    earned = [(T0, "a", 50), (T0 + timedelta(days=20), "b", 10)]
    spent = [(T0 + timedelta(days=15), "r", 50)]  # "a" already dead, "b" not yet earned
    bal = pts.replay_balance(earned, spent, T0 + timedelta(days=21), expiry_days=10)
    assert bal.balance == 10


def test_replay_without_expiry() -> None:
    bal = pts.replay_balance([(T0, "a", 7)], [], T0 + timedelta(days=9999), None)
    assert (bal.balance, bal.next_expiry, bal.expiring) == (7, None, ())


def test_tier_progress_and_almost_there() -> None:
    tiers = pts.parse_tiers(TIERS)
    prog = pts.tier_progress(110, tiers)
    assert [(p.missing, p.ready, p.percent) for p in prog] == [
        (0, True, 100),
        (10, False, 92),
        (190, False, 37),
    ]
    assert pts.almost_there(110, tiers)  # 10 of 120 left
    assert not pts.almost_there(60, tiers)
    assert not pts.almost_there(500, tiers)  # nothing left to reach


def test_expiring_within() -> None:
    bal = pts.PointsBalance(15, T0, ((5, T0), (10, T0 + timedelta(days=30))))
    assert pts.expiring_within(bal, T0 + timedelta(days=7)) == (5, T0)
    assert pts.expiring_within(bal, T0 - timedelta(days=1)) == (0, None)


# ------------------------------------------------------------------ rule validation
def _rule(**kw) -> LoyaltyRule:
    base = {
        "id": "r",
        "business_id": "b",
        "version": 1,
        "created_at": T0,
        "rule_type": "points",
        "stamps_required": 1,
        "reward_description": "",
        "cop_per_point": 1000,
        "tiers": TIERS,
    }
    base.update(kw)
    return LoyaltyRule(**base)


def test_points_rule_mirrors_cheapest_tier() -> None:
    rule = _rule()
    assert (rule.stamps_required, rule.reward_description) == (50, "Café gratis")
    assert rule.is_points and rule.needs_amount
    assert len(rule.tier_list) == 3


@pytest.mark.parametrize(
    "kw",
    [{"cop_per_point": None}, {"cop_per_point": 0}, {"tiers": ""}, {"min_purchase_cop": 0}],
)
def test_points_rule_validation(kw) -> None:
    with pytest.raises(ValueError):
        _rule(**kw)


def test_stamp_rules_refuse_points_fields() -> None:
    with pytest.raises(ValueError):
        _rule(rule_type="visit", stamps_required=5, reward_description="x")
    visit = _rule(
        rule_type="visit", stamps_required=5, reward_description="x", cop_per_point=None, tiers=""
    )
    assert not visit.is_points and not visit.needs_amount and visit.tier_list == ()


# ------------------------------------------------------------------ service flow
def test_purchase_earns_points_and_progress(cafe: LoyaltyService) -> None:
    res = _buy(cafe, 35_500)
    assert res.ok and res.stamp.points == 35
    assert "Sumaste 35 puntos" in res.receipt
    p = cafe.get_progress(PHONE)
    assert (p.points, p.remaining, p.reward_available, p.is_points) == (35, 15, False, True)
    assert [t.missing for t in p.tiers] == [15, 85, 265]


def test_too_small_purchase_gets_no_code(cafe: LoyaltyService) -> None:
    with pytest.raises(ValueError, match="para sumar puntos"):
        cafe.generate_auth_code("Caja", 800)


def test_minimum_purchase_applies_to_points(service: LoyaltyService) -> None:
    business = Business(id="b4", name="Tienda")
    service.save_business(business)
    service.create_rule(
        business,
        rule_type="points",
        stamps_required=1,
        reward_description="x",
        cop_per_point=500,
        min_purchase_cop=10_000,
        tiers="20|Dulce",
    )
    with pytest.raises(ValueError, match=r"\$10\.000"):
        service.generate_auth_code("", 9_000)


def test_pin_stamp_on_points_rule(cafe: LoyaltyService) -> None:
    res = cafe.stamp_with_pin(PHONE, STAFF_PIN, amount_cop=60_000)
    assert res.ok and res.progress.points == 60 and res.progress.reward_available


def test_redeem_chosen_tier(cafe: LoyaltyService) -> None:
    _buy(cafe, 130_000)
    res = cafe.redeem_reward(PHONE, STAFF_PIN, "Caja", tier=1)
    assert res.ok and res.redemption.points_consumed == 120
    assert res.redemption.reward_label == "Almuerzo gratis"
    assert "Le quedan 10 puntos" in res.receipt
    assert cafe.get_progress(PHONE).points == 10


def test_redeem_refuses_unaffordable_or_missing_tier(cafe: LoyaltyService) -> None:
    _buy(cafe, 60_000)
    assert cafe.redeem_reward(PHONE, STAFF_PIN, tier=1).reason.value == "SIN_PREMIO"
    assert cafe.redeem_reward(PHONE, STAFF_PIN).reason.value == "PREMIO_INVALIDO"
    assert cafe.redeem_reward(PHONE, STAFF_PIN, tier=9).reason.value == "PREMIO_INVALIDO"
    assert cafe.redeem_reward(PHONE, "0000", tier=0).reason.value == "PIN_INVALIDO"


def test_points_expire(cafe: LoyaltyService, clock: FrozenClock) -> None:
    _buy(cafe, 40_000)
    clock.advance(days=90)
    assert cafe.get_progress(PHONE).points == 0


def test_edit_points_rule_keeps_tiers_and_switch_back(cafe: LoyaltyService) -> None:
    edited = cafe.edit_rule(stamp_expiry_days=30)
    assert edited.tiers == TIERS and edited.cop_per_point == 1000
    visit = cafe.edit_rule(rule_type="visit", stamps_required=5, reward_description="Corte")
    assert not visit.is_points and visit.tiers == ""


def test_points_survive_excel_round_trip(tmp_path) -> None:
    clock = FrozenClock(T0)
    repo = ExcelRepository(tmp_path / "loyalty.xlsx")
    svc = LoyaltyService(repo, clock, staff_pin=STAFF_PIN, code_pepper=PEPPER)
    business = Business(id="b5", name="Café Excel")
    svc.save_business(business)
    svc.create_rule(
        business,
        rule_type="points",
        stamps_required=1,
        reward_description="x",
        cop_per_point=1000,
        tiers=TIERS,
    )
    svc.register_customer("Luis", PHONE, True)
    plain, _ = svc.generate_auth_code("", 70_000)
    svc.register_stamp(PHONE, plain)
    svc.redeem_reward(PHONE, STAFF_PIN, tier=0)
    again = LoyaltyService(
        ExcelRepository(tmp_path / "loyalty.xlsx"), clock, staff_pin=STAFF_PIN, code_pepper=PEPPER
    )
    assert again.get_progress(PHONE).points == 20
    assert again.get_active_rule().tier_list[2].reward == "Bono de $30.000"


# ------------------------------------------------------------------ reminders and reports
def test_points_reminders(cafe: LoyaltyService, repo, clock: FrozenClock) -> None:
    from sava_loyalty import reminders, retention

    rule = cafe.get_active_rule()
    cafe.register_customer("Beto", "3007654321", True)
    cafe.register_customer("Caro", "3011112222", True)
    cafe.register_customer("Dani", "3023334444", True)
    _buy(cafe, 60_000)  # Ana: reward ready
    plain, _ = cafe.generate_auth_code("", 45_000)
    cafe.register_stamp("3007654321", plain)  # Beto: 45 of 50 -> almost there
    plain, _ = cafe.generate_auth_code("", 10_000)
    cafe.register_stamp("3011112222", plain)  # Caro: 10 points, far from everything
    clock.advance(days=85)  # every lot now expires within 7 days
    items = reminders.build_reminders(
        repo.list_customers(), repo.list_stamps(), repo.list_redemptions(), rule, "Café", clock()
    )
    kinds = {i.name: i.kind for i in items}
    assert kinds["Ana Pérez"] is reminders.ReminderKind.PREMIO_LISTO
    assert kinds["Beto"] is reminders.ReminderKind.SELLOS_POR_VENCER
    assert "Dani" not in kinds
    ana = next(i for i in items if i.name == "Ana Pérez")
    assert ana.is_points and ana.unit == "puntos" and ana.label == "Premio listo"
    assert "te alcanzan para Café gratis" in ana.message
    beto = next(i for i in items if i.name == "Beto")
    assert beto.label == "Puntos por vencer" and "45 de tus puntos vencen" in beto.message

    clock.advance(days=-80)  # nothing expiring soon now
    items = reminders.build_reminders(
        repo.list_customers(), repo.list_stamps(), repo.list_redemptions(), rule, "Café", clock()
    )
    beto = next(i for i in items if i.name == "Beto")
    assert beto.kind is reminders.ReminderKind.CASI_PREMIO
    assert "te faltan 5 para Café gratis" in beto.message
    assert "Caro" not in {i.name for i in items}

    stats = retention.redemption_stats(
        repo.list_customers(), repo.list_stamps(), repo.list_redemptions(), rule, clock()
    )
    assert (stats.rewards_pending, stats.customers_pending) == (1, 1)


def test_points_message_needs_date() -> None:
    from sava_loyalty import reminders

    with pytest.raises(ValueError):
        reminders.reminder_message(
            reminders.ReminderKind.SELLOS_POR_VENCER,
            first_name="A",
            business_name="B",
            rule=_rule(),
            valid_count=5,
        )
    text = reminders.reminder_message(
        reminders.ReminderKind.CASI_PREMIO,
        first_name="A",
        business_name="B",
        rule=_rule(),
        valid_count=400,
    )
    assert "Bono de $30.000" in text


def test_points_card_html_escapes_and_marks_ready() -> None:
    from sava_loyalty.card import points_card_html

    out = points_card_html(
        60, [(50, "Café <b>"), (120, "Almuerzo")], "#1D4ED8", title="Café & Co", holder="Ana"
    )
    assert "Café &lt;b&gt;" in out and "Café &amp; Co" in out
    assert 'data-ready="1"' in out and "Te faltan 60" in out
    assert "--pct:50%" in out and ">60<small>puntos" in out
    assert "Tarjeta de puntos" in points_card_html(-5, [(10, "x")], "bad")


def test_points_demo_seeds_balances(repo, service, clock) -> None:
    from sava_loyalty.demo import DEMO_PRESETS, seed_demo

    assert DEMO_PRESETS["puntos"] == ("SAVA Puntos Demo", "sava-puntos")
    seed_demo(repo, service, "puntos", clock())
    rule = service.get_active_rule()
    assert rule.is_points and len(rule.tier_list) == 3
    assert service.get_progress("3222074527").points == 150  # SAVA's own number
    balances = [service.get_progress(f"+57300000000{i}").points for i in range(2, 7)]
    assert balances == [75, 40, 15, 48, 0]
