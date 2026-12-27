"""Stamps worth the purchase value: 1 stamp per $40.000, bigger purchases add a share."""

from __future__ import annotations

import dataclasses
from datetime import timedelta

import openpyxl
import pytest

from sava_loyalty import guide, rules, wallet
from sava_loyalty import stamp_value as sv
from sava_loyalty.card import stamp_card_html
from sava_loyalty.models import Business, LoyaltyRule
from sava_loyalty.reminders import ReminderKind, build_reminders, reminder_message
from sava_loyalty.repository import TABLES, ExcelRepository
from sava_loyalty.services import LoyaltyService

from .conftest import PEPPER, STAFF_PIN, START, FrozenClock

PHONE = "3001234567"
CHIP = "Chip NFC gratis"


def _fields(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "stamp_value_cop": 40_000,
        "stamps_for_reward": 3,
        "reward": CHIP,
        "cop_per_point": 1_000,
    }
    base.update(over)
    return sv.rule_fields(**base)  # type: ignore[arg-type]


def _rule(**over: object) -> LoyaltyRule:
    extra = {k: over.pop(k) for k in ("stamp_expiry_days", "carry_over") if k in over}
    return LoyaltyRule(
        id="rule_sv",
        business_id="b",
        version=1,
        created_at=START,
        min_hours_between_stamps=0,
        **_fields(**over),  # type: ignore[arg-type]
        **extra,  # type: ignore[arg-type]
    )


@pytest.fixture
def chips(service: LoyaltyService) -> LoyaltyService:
    business = Business(id="sava", name="SAVA Chips")
    service.save_business(business)
    service.create_rule(business, min_hours_between_stamps=0, **_fields())
    service.register_customer("Ana Pérez", PHONE, True)
    return service


def _buy(svc: LoyaltyService, amount: int):
    plain, _ = svc.generate_auth_code("Caja", amount)
    return svc.register_stamp(PHONE, plain)


# ------------------------------------------------------------------ pure arithmetic
def test_points_per_stamp_and_validation() -> None:
    assert sv.points_per_stamp(40_000, 1_000) == 40
    assert sv.points_per_stamp(40_000, 40_000) == 1
    with pytest.raises(ValueError, match="no pueden ser más"):
        sv.points_per_stamp(40_000, 50_000)
    with pytest.raises(ValueError, match="múltiplo"):
        sv.points_per_stamp(40_000, 3_000)
    for bad in (0, True, 1.5, sv.MAX_STAMP_VALUE_COP + 1):
        with pytest.raises(ValueError, match="número entero"):
            sv.points_per_stamp(bad, 1_000)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("amount", "points", "stamps"),
    [
        (40_000, 40, "1 sello"),
        (70_000, 70, "1,75 sellos"),
        (39_000, 0, "0 sellos"),
        (120_000, 120, "3 sellos"),
        (60_000, 60, "1,5 sellos"),
        (None, 0, "0 sellos"),
    ],
)
def test_purchase_points_examples(amount, points, stamps) -> None:
    got = sv.purchase_points(amount, cop_per_point=1_000, stamp_value_cop=40_000)
    assert got == points
    assert sv.format_stamps(got, 40) == stamps


def test_max_stamps_per_purchase_caps_the_points() -> None:
    capped = sv.purchase_points(120_000, cop_per_point=1_000, stamp_value_cop=40_000, max_stamps=2)
    assert capped == 80  # 2 stamps of 40 points
    assert (
        sv.purchase_points(70_000, cop_per_point=1_000, stamp_value_cop=40_000, max_stamps=2) == 70
    )


def test_hundredths_round_down_and_format() -> None:
    assert sv.stamp_hundredths(13, 40) == 32  # 0,325 shows 0,32: never more than they have
    assert sv.stamp_hundredths(5, 0) == 0
    assert sv.format_amount(175) == "1,75"
    assert sv.format_amount(225) == "2,25"
    assert sv.format_amount(5) == "0,05"
    assert sv.format_amount(-3) == "0"


def test_purchases_hint() -> None:
    hint = sv.purchases_hint(50, cop_per_point=1_000, stamp_value_cop=40_000)
    assert hint == "2 compras de $40.000 o 1 de $50.000"
    assert sv.purchases_hint(30, cop_per_point=1_000, stamp_value_cop=40_000) == (
        "1 compra de $40.000"
    )
    assert sv.purchases_hint(0, cop_per_point=1_000, stamp_value_cop=40_000) == ""
    capped = sv.purchases_hint(100, cop_per_point=1_000, stamp_value_cop=40_000, max_stamps=2)
    assert capped == "3 compras de $40.000"  # one purchase can't give 100 points with a cap of 2


def test_rule_fields_and_preview_table() -> None:
    fields = _fields()
    assert fields["tiers"] == f"120|{CHIP}"
    assert fields["stamps_required"] == 120 and fields["min_purchase_cop"] == 40_000
    with pytest.raises(ValueError, match="de 1 a 50"):
        _fields(stamps_for_reward=0)
    prev = sv.preview(stamp_value_cop=40_000, stamps_for_reward=3)
    assert [(r.amount_cop, r.points, r.stamps) for r in prev.rows] == [
        (40_000, 40, "1 sello"),
        (70_000, 70, "1,75 sellos"),
        (100_000, 100, "2,5 sellos"),
        (120_000, 120, "3 sellos"),
    ]
    assert prev.reward_points == 120 and prev.reward_spend_cop == 120_000
    assert prev.summary == "El premio sale con $120.000 en compras."
    capped = sv.preview(stamp_value_cop=40_000, stamps_for_reward=3, max_stamps=2)
    assert capped.rows[-1].points == 80 and capped.rows[-1].stamps == "2 sellos"


# ------------------------------------------------------------------ model
def test_model_mirrors_and_validates() -> None:
    rule = _rule()
    assert rule.is_points and rule.is_stamp_value
    assert (rule.points_per_stamp, rule.reward_stamps, rule.stamps_required) == (40, 3, 120)
    assert rule.min_purchase_cop == 40_000
    assert rules.meets_minimum_purchase(rule, 40_000)
    assert not rules.meets_minimum_purchase(rule, 39_999)
    assert rules.points_earned(rule, 70_000) == 70
    with pytest.raises(ValueError, match="un solo premio"):
        dataclasses.replace(rule, tiers=f"120|{CHIP};240|Otro")
    with pytest.raises(ValueError, match="sellos enteros"):
        dataclasses.replace(rule, tiers=f"100|{CHIP}")
    with pytest.raises(ValueError, match="max_stamps_per_purchase"):
        dataclasses.replace(rule, max_stamps_per_purchase=0)
    assert dataclasses.replace(rule, min_purchase_cop=5).min_purchase_cop == 40_000


def test_other_rule_types_reject_the_new_fields() -> None:
    plain = LoyaltyRule(
        id="r",
        business_id="b",
        version=1,
        created_at=START,
        rule_type="points",
        stamps_required=1,
        reward_description="x",
        cop_per_point=1000,
        tiers="50|Café;120|Almuerzo",
    )
    assert not plain.is_stamp_value and plain.points_per_stamp == 0 and plain.reward_stamps == 0
    assert rules.points_earned(plain, 70_500) == 70  # unchanged plain points
    with pytest.raises(ValueError, match="máximo de sellos"):
        dataclasses.replace(plain, max_stamps_per_purchase=2)
    visit = LoyaltyRule(
        id="v",
        business_id="b",
        version=1,
        created_at=START,
        rule_type="visit",
        stamps_required=5,
        reward_description="Corte",
    )
    assert rules.points_earned(visit, 70_000) == 0
    with pytest.raises(ValueError, match="valor del sello"):
        dataclasses.replace(visit, stamp_value_cop=40_000)


# ------------------------------------------------------------------ service: the owner's examples
def test_example_purchases(chips: LoyaltyService) -> None:
    res = _buy(chips, 40_000)
    assert res.stamp.points == 40 and res.progress.points == 40
    assert "Sumaste 40 puntos (1 sello)" in res.receipt
    with pytest.raises(ValueError, match=r"\$40\.000 o más para sumar sellos"):
        chips.generate_auth_code("Caja", 39_000)
    res = _buy(chips, 70_000)
    assert res.stamp.points == 70 and res.progress.points == 110


def test_three_purchases_of_70k_give_the_reward_and_leave_2_25(chips: LoyaltyService) -> None:
    first = _buy(chips, 70_000)
    assert sv.status_line(first.progress.rule, 70) == (
        "1,75 sellos · 70 de 120 puntos · te faltan 50 puntos (2 compras de $40.000 o 1 de $50.000)"
    )
    _buy(chips, 70_000)
    third = _buy(chips, 70_000)
    assert third.progress.points == 210 and third.progress.reward_available
    red = chips.redeem_reward(PHONE, STAFF_PIN, "Caja", tier=0)
    assert red.ok and red.redemption.points_consumed == 120
    assert red.progress.points == 90
    assert "Le quedan 90 puntos (2,25 sellos)" in red.receipt
    assert chips.redeem_reward(PHONE, STAFF_PIN, tier=0).reason.value == "SIN_PREMIO"


def test_single_120k_purchase_gives_the_reward_unless_capped(chips: LoyaltyService) -> None:
    assert _buy(chips, 120_000).progress.reward_available
    chips.edit_rule(**_fields(max_stamps_per_purchase=2))
    rule = chips.get_active_rule()
    assert rule.max_stamps_per_purchase == 2 and rule.version == 2
    second = _buy(chips, 120_000)
    assert second.stamp.points == 80  # capped at 2 stamps
    assert second.progress.points == 200  # carry-over keeps the first 120


def test_switch_from_purchase_stamps_keeps_their_value(perfume: LoyaltyService, clock) -> None:
    perfume.register_customer("Ana Pérez", PHONE, True)
    for _ in range(4):
        assert perfume.stamp_with_pin(PHONE, STAFF_PIN, amount_cop=50_000).ok
        clock.advance(hours=21)
    perfume_rule = perfume.get_active_rule()
    perfume.edit_rule(stamps_required=3)
    assert perfume.redeem_reward(PHONE, STAFF_PIN).ok  # 3 old stamps used, 1 left
    perfume.edit_rule(**_fields(), min_hours_between_stamps=0)
    rule = perfume.get_active_rule()
    assert rule.is_stamp_value and rule.stamp_expiry_days == perfume_rule.stamp_expiry_days
    progress = perfume.get_progress(PHONE)
    assert progress.points == 40  # the unused old stamp = 1 full stamp
    assert _buy(perfume, 70_000).progress.points == 110
    clock.advance(
        days=120, hours=-1
    )  # the old stamp expires on its own date (120 days from when earned)
    assert perfume.get_progress(PHONE).points == 70


def test_old_stamps_need_carry_over(perfume: LoyaltyService) -> None:
    perfume.register_customer("Ana Pérez", PHONE, True)
    assert perfume.stamp_with_pin(PHONE, STAFF_PIN, amount_cop=50_000).ok
    perfume.edit_rule(**_fields(), carry_over=False)
    assert perfume.get_progress(PHONE).points == 0


def test_switch_back_to_plain_points_and_stamps(chips: LoyaltyService) -> None:
    _buy(chips, 70_000)
    chips.edit_rule(rule_type="points", tiers="50|Café", stamp_value_cop=None)
    rule = chips.get_active_rule()
    assert not rule.is_stamp_value and rule.max_stamps_per_purchase is None
    chips.edit_rule(
        rule_type="visit", stamps_required=5, reward_description="Corte", min_purchase_cop=None
    )
    rule = chips.get_active_rule()
    assert rule.stamp_value_cop is None and rule.cop_per_point is None


def test_excel_round_trip_and_old_workbook(tmp_path) -> None:
    path = tmp_path / "sv.xlsx"
    repo = ExcelRepository(path)
    rule = _rule(max_stamps_per_purchase=2)
    repo.add_rule(rule)
    loaded = ExcelRepository(path).get_rule(rule.id)
    assert loaded == rule
    # An older workbook without the two new columns still loads: they default to None.
    old = tmp_path / "old.xlsx"
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for table, cols in TABLES.items():
        ws = wb.create_sheet(table)
        ws.append([c for c in cols if c not in ("stamp_value_cop", "max_stamps_per_purchase")])
    wb["rules"].append(
        ["r1", "b", 1, START.isoformat(), "purchase", 3, "Chip", 40000, 0, None, True, None, ""]
    )
    wb.save(old)
    legacy = ExcelRepository(old).get_rule("r1")
    assert legacy.stamp_value_cop is None and legacy.max_stamps_per_purchase is None
    assert not legacy.is_stamp_value


# ------------------------------------------------------------------ texts
def test_guide_texts(chips: LoyaltyService) -> None:
    rule = chips.get_active_rule()
    business = chips.get_business()
    earn = guide.how_it_works(rule, business.name)["Cómo sumo"]
    assert earn[0] == "Cada compra de $40.000 suma 1 sello; $70.000 suman 1,75 sellos."
    assert "40 puntos = 1 sello" in earn[1]
    assert guide.how_it_works(rule, "x")["Mis premios"][0] == (
        f"Con 3 sellos (120 puntos) ganas: {CHIP}."
    )
    assert guide.promise(rule) == f"Junta 3 sellos y gana: {CHIP}"
    steps = guide.earn_steps(rule)
    assert steps[0].detail.startswith("Cada compra de $40.000") and "3 sellos" in steps[2].detail
    assert guide.prizes(rule) == [guide.Prize(CHIP, "3 sellos · 120 puntos")]
    progress = _buy(chips, 70_000).progress
    nudge = guide.next_reward(progress)
    assert nudge.headline == "Te faltan 1,25 sellos" and nudge.percent == 58 and not nudge.ready
    assert "70 de 120 puntos" in nudge.detail
    assert guide.stamp_value_card_note(progress).startswith("1,75 sellos")
    prize = guide.prizes(rule, progress)[0]
    assert prize.status == "Te faltan 50 puntos (2 compras de $40.000 o 1 de $50.000)"
    faq = dict(guide.faq(rule, business))
    assert len(faq) == 3
    assert "$70.000 suman 1,75 sellos" in faq["¿Cómo sumo?"]
    assert "lo que sobra cuenta para tu próxima compra" in faq["¿Cómo sumo?"]
    assert "se descuentan esos puntos" in faq["¿Cómo reclamo mi premio?"]
    assert "dura" not in faq["¿Cómo reclamo mi premio?"]  # no expiry in this rule
    _buy(chips, 70_000)
    ready = guide.next_reward(chips.get_progress(PHONE))
    assert ready.ready and ready.headline == "¡Tu premio está listo!"


def test_guide_texts_with_cap_and_expiry() -> None:
    rule = _rule(max_stamps_per_purchase=1, stamp_expiry_days=90)
    business = Business(id="b", name="Tienda")
    earn = guide.how_it_works(rule, "Tienda")
    assert earn["Cómo sumo"][0] == "Cada compra de $40.000 suma 1 sello."
    assert earn["Cómo sumo"][-1] == "Máximo 1 sello por compra."
    assert earn["Mis premios"][-1] == "Tus sellos duran 90 días."
    faq = dict(guide.faq(rule, business))
    assert "Lo que sumas en cada compra dura 90 días" in faq["¿Cómo reclamo mi premio?"]
    assert "Cada compra suma máximo 1 sello." in faq["¿Cómo sumo?"]
    assert sv.purchase_text(rule, 120_000) == (
        "Esta compra suma 40 puntos = 1 sello (máximo 1 por compra)."
    )
    assert sv.purchase_text(rule, None) == ""
    assert sv.purchase_text(rule, 30_000).startswith("Con $30.000 no suma")
    assert sv.purchase_text(_rule(), 70_000) == "Esta compra suma 70 puntos = 1,75 sellos."
    assert sv.points_line(rule) == "1 punto por cada $1.000 · 40 puntos = 1 sello"


def test_reminders_speak_in_stamps(chips: LoyaltyService, repo, clock: FrozenClock) -> None:
    rule = chips.get_active_rule()
    kw = {"first_name": "Ana", "business_name": "SAVA", "rule": rule}
    ready = reminder_message(ReminderKind.PREMIO_LISTO, valid_count=130, **kw)
    assert "3,25 sellos" in ready and CHIP in ready
    almost = reminder_message(ReminderKind.CASI_PREMIO, valid_count=110, **kw)
    assert "Llevas 2,75 sellos: con 1 compra de $40.000 ganas" in almost
    when = clock() + timedelta(days=3)
    one = reminder_message(
        ReminderKind.SELLOS_POR_VENCER, valid_count=80, expiring_count=40, expiring_on=when, **kw
    )
    assert "1 sello de tu tarjeta vence el" in one
    some = reminder_message(
        ReminderKind.SELLOS_POR_VENCER, valid_count=80, expiring_count=70, expiring_on=when, **kw
    )
    assert "1,75 sellos de tu tarjeta vencen el" in some
    with pytest.raises(ValueError, match="expiring_on"):
        reminder_message(ReminderKind.SELLOS_POR_VENCER, valid_count=80, **kw)
    _buy(chips, 120_000)
    found = build_reminders(
        repo.list_customers(), repo.list_stamps(), repo.list_redemptions(), rule, "SAVA", clock()
    )
    assert [r.kind for r in found] == [ReminderKind.PREMIO_LISTO]


def test_card_partial_stamp_and_wallet(chips: LoyaltyService) -> None:
    html = stamp_card_html(
        1, 3, "#1D4ED8", "<Chip>", partial=75, count="1,75/3", note="70 de 120 puntos"
    )
    assert 'data-state="partial" data-next="1" style="--i:1;--fill:75%">2</div>' in html
    assert ">1,75/3<" in html and "70 de 120 puntos" in html and "&lt;Chip&gt;" in html
    assert "--pct:58%" in html
    full = stamp_card_html(3, 3, "#1D4ED8", "Chip", partial=50)
    assert 'data-state="partial"' not in full and ">3/3<" in full
    progress = _buy(chips, 70_000).progress
    assert wallet._balance(progress) == {"label": "Sellos", "balance": {"string": "1,75/3"}}
    assert wallet._next_reward_text(progress).startswith("1,75 sellos · 70 de 120 puntos")


def test_reports_count_rewards_in_points(chips: LoyaltyService, repo, clock) -> None:
    _buy(chips, 70_000)
    _buy(chips, 70_000)
    rule = chips.get_active_rule()
    bal = rules.points_balance_of(repo.list_stamps(), repo.list_redemptions(), rule, clock())
    assert bal.balance == 140 and bal.balance // rule.stamps_required == 1


def test_service_with_excel_repository(tmp_path) -> None:
    svc = LoyaltyService(
        ExcelRepository(tmp_path / "x.xlsx"), FrozenClock(), staff_pin=STAFF_PIN, code_pepper=PEPPER
    )
    business = Business(id="sava", name="SAVA")
    svc.save_business(business)
    svc.create_rule(business, min_hours_between_stamps=0, **_fields())
    svc.register_customer("Ana", PHONE, True)
    assert svc.stamp_with_pin(PHONE, STAFF_PIN, amount_cop=70_000).progress.points == 70
