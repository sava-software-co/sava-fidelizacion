from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

import pytest

from sava_loyalty.models import Customer, LoyaltyRule, Redemption, Stamp
from sava_loyalty.reminders import (
    ReminderKind,
    build_reminders,
    reminder_message,
    spanish_date,
    whatsapp_link,
)

NOW = datetime(2026, 12, 18, 17, 0, tzinfo=UTC)  # 12:00 in Bogota


def rule(**over: object) -> LoyaltyRule:
    fields: dict[str, object] = {
        "id": "r1",
        "business_id": "b1",
        "version": 1,
        "created_at": NOW - timedelta(days=200),
        "rule_type": "visit",
        "stamps_required": 5,
        "reward_description": "Corte gratis",
        "stamp_expiry_days": 120,
    }
    fields.update(over)
    return LoyaltyRule(**fields)  # type: ignore[arg-type]


def customer(cid: str, name: str, digit: int, consent: bool = True) -> Customer:
    return Customer(
        id=cid,
        name=name,
        phone_e164=f"+57300000000{digit}",
        created_at=NOW - timedelta(days=300),
        data_consent=consent,
        consent_at=NOW - timedelta(days=300) if consent else None,
    )


def stamps_for(cid: str, ages_days: list[int]) -> list[Stamp]:
    return [
        Stamp(
            id=f"{cid}_s{i}",
            customer_id=cid,
            rule_id="r1",
            created_at=NOW - timedelta(days=age),
            auth_code_id="a",
        )
        for i, age in enumerate(ages_days)
    ]


def test_whatsapp_link_encodes_text_and_drops_plus() -> None:
    url = whatsapp_link("+573001234567", "Hola Ana, ¿vienes? 50% & más")
    assert url.startswith("https://wa.me/573001234567?text=")
    assert " " not in url and "&" not in url.split("?text=")[1]
    assert unquote(url.split("?text=")[1]) == "Hola Ana, ¿vienes? 50% & más"


def test_spanish_date_uses_bogota_day() -> None:
    # 03:00 UTC on Jan 1 is still Dec 31 in Bogota.
    assert spanish_date(datetime(2027, 1, 1, 3, 0, tzinfo=UTC)) == "31 de diciembre"


def test_one_stamp_away_gets_casi_premio() -> None:
    out = build_reminders(
        [customer("c1", "Ana Gómez", 1)],
        stamps_for("c1", [40, 30, 20, 10]),
        [],
        rule(),
        "Barbería",
        NOW,
    )
    assert len(out) == 1
    r = out[0]
    assert r.kind is ReminderKind.CASI_PREMIO
    assert r.label == "A un sello"
    assert r.valid_stamps == 4
    assert r.phone_display == "300 000 0001"
    assert "Hola Ana, te saludamos de Barbería." in r.message
    assert "con tu próxima visita ganas Corte gratis" in r.message
    assert r.whatsapp_url.startswith("https://wa.me/573000000001?text=Hola%20Ana")


def test_purchase_rule_talks_about_next_purchase() -> None:
    purchase = rule(rule_type="purchase", min_purchase_cop=50_000)
    out = build_reminders(
        [customer("c1", "Ana", 1)], stamps_for("c1", [4, 3, 2, 1]), [], purchase, "Perfumes", NOW
    )
    assert "con tu próxima compra ganas" in out[0].message


def test_reward_ready_wins_over_other_kinds() -> None:
    out = build_reminders(
        [customer("c1", "Ana", 1)], stamps_for("c1", [118, 50, 40, 30, 20]), [], rule(), "B", NOW
    )
    assert out[0].kind is ReminderKind.PREMIO_LISTO
    assert "¡Ya tienes tu premio: Corte gratis!" in out[0].message


def test_expiring_stamps_reminder_names_the_date_and_count() -> None:
    # Two stamps are 115 and 116 days old: they expire in 5 and 4 days (window = 7).
    out = build_reminders(
        [customer("c1", "Beto", 2)], stamps_for("c1", [116, 115]), [], rule(), "B", NOW
    )
    r = out[0]
    assert r.kind is ReminderKind.SELLOS_POR_VENCER
    assert r.expiring_stamps == 2
    assert r.expiring_on == NOW + timedelta(days=4)
    assert "Tu 2 sellos vencen el 22 de diciembre" in r.message
    assert "Llevas 2 de 5" in r.message


def test_single_expiring_stamp_wording() -> None:
    text = reminder_message(
        ReminderKind.SELLOS_POR_VENCER,
        first_name="Caro",
        business_name="B",
        rule=rule(),
        valid_count=3,
        expiring_count=1,
        expiring_on=NOW,
    )
    assert "Tu sello vence el 18 de diciembre" in text


def test_expiring_message_requires_date() -> None:
    with pytest.raises(ValueError):
        reminder_message(
            ReminderKind.SELLOS_POR_VENCER,
            first_name="A",
            business_name="B",
            rule=rule(),
            valid_count=1,
            expiring_count=1,
        )


def test_window_limits_expiring_reminders() -> None:
    stamps = stamps_for("c1", [100])  # expires in 20 days
    assert build_reminders([customer("c1", "Ana", 1)], stamps, [], rule(), "B", NOW) == []
    out = build_reminders(
        [customer("c1", "Ana", 1)], stamps, [], rule(), "B", NOW, expiry_window_days=30
    )
    assert out[0].kind is ReminderKind.SELLOS_POR_VENCER


def test_window_must_be_positive() -> None:
    with pytest.raises(ValueError):
        build_reminders([], [], [], rule(), "B", NOW, expiry_window_days=0)


def test_skips_customers_without_consent_stamps_or_need() -> None:
    customers = [
        customer("c1", "Sin permiso", 1, consent=False),
        customer("c2", "Sin sellos", 2),
        customer("c3", "Lejos", 3),
    ]
    stamps = stamps_for("c1", [4, 3, 2, 1]) + stamps_for("c3", [10])
    assert build_reminders(customers, stamps, [], rule(), "B", NOW) == []


def test_redeemed_and_expired_stamps_do_not_count() -> None:
    stamps = stamps_for("c1", [60, 50, 40, 30, 20, 10, 5, 3, 200])  # last one expired
    redemption = Redemption(
        id="red1",
        customer_id="c1",
        rule_id="r1",
        created_at=NOW - timedelta(days=15),
        stamps_consumed=5,
        stamp_ids=";".join(s.id for s in stamps[:5]),
    )
    out = build_reminders([customer("c1", "Ana", 1)], stamps, [redemption], rule(), "B", NOW)
    assert out == []  # 3 valid stamps left: not one away, none expiring soon


def test_never_expiring_rule_has_no_expiry_reminders() -> None:
    out = build_reminders(
        [customer("c1", "Ana", 1)],
        stamps_for("c1", [900, 800, 700, 600]),
        [],
        rule(stamp_expiry_days=None),
        "B",
        NOW,
    )
    assert out[0].kind is ReminderKind.CASI_PREMIO
    assert out[0].expiring_on is None


def test_order_is_reward_then_expiring_soonest_then_one_away() -> None:
    customers = [
        customer("c1", "Zoe", 1),
        customer("c2", "Ana", 2),
        customer("c3", "Mia", 3),
        customer("c4", "Luz", 4),
    ]
    stamps = (
        stamps_for("c1", [4, 3, 2, 1])  # one away
        + stamps_for("c2", [115])  # expires in 5 days
        + stamps_for("c3", [117])  # expires in 3 days
        + stamps_for("c4", [5, 4, 3, 2, 1])  # reward ready
    )
    out = build_reminders(customers, stamps, [], rule(), "B", NOW)
    assert [r.name for r in out] == ["Luz", "Mia", "Ana", "Zoe"]


def test_come_back_message_mentions_reward_when_there_is_a_rule() -> None:
    from sava_loyalty.reminders import come_back_message

    with_rule = come_back_message("Ana", "Barbería", rule())
    assert with_rule.startswith("Hola Ana, te saludamos de Barbería. ¡Hace rato no te vemos!")
    assert "ganas Corte gratis" in with_rule
    assert "ganas" not in come_back_message("Ana", "Barbería", None)
