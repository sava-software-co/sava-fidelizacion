from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, unquote, urlparse

import pytest

from sava_loyalty import insights
from sava_loyalty.insights import ReminderKind
from sava_loyalty.models import Customer, LoyaltyRule, Redemption, Stamp
from sava_loyalty.phone import InvalidPhoneError

NOW = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)  # 13:00 in Bogota, Friday 18
BIZ = "Barbería X"


def rule(required: int = 5, expiry: int | None = 120, *, rid: str = "r", carry: bool = True):
    return LoyaltyRule(
        id=rid,
        business_id="b",
        version=1,
        created_at=NOW - timedelta(days=400),
        rule_type="visit",
        stamps_required=required,
        reward_description="Corte gratis",
        stamp_expiry_days=expiry,
        carry_over=carry,
    )


def cust(cid: str, name: str = "Ana María", phone: str = "+573000000001", consent: bool = True):
    return Customer(
        id=cid,
        name=name,
        phone_e164=phone,
        created_at=NOW - timedelta(days=300),
        data_consent=consent,
        consent_at=NOW - timedelta(days=300) if consent else None,
    )


def stamps_for(cid: str, ages_days: list[float], *, rid: str = "r") -> list[Stamp]:
    return [
        Stamp(
            id=f"{cid}_s{i}",
            customer_id=cid,
            rule_id=rid,
            created_at=NOW - timedelta(days=age),
            auth_code_id="a",
        )
        for i, age in enumerate(ages_days)
    ]


def text_of(link: str) -> str:
    return parse_qs(urlparse(link).query)["text"][0]


# --------------------------------------------------------------------------- wa.me links
def test_whatsapp_link_uses_digits_and_encodes_text() -> None:
    link = insights.whatsapp_link("+573001234567", "Hola Ana, ¿vienes? 50% & más #1")
    assert link.startswith("https://wa.me/573001234567?text=")
    encoded = link.split("text=", 1)[1]
    assert " " not in encoded and "&" not in encoded and "#" not in encoded
    assert unquote(encoded) == "Hola Ana, ¿vienes? 50% & más #1"


def test_whatsapp_link_normalizes_and_rejects_bad_phones() -> None:
    assert insights.whatsapp_link("300 123 4567", "x").startswith("https://wa.me/573001234567?")
    with pytest.raises(InvalidPhoneError):
        insights.whatsapp_link("6012345678", "x")


# --------------------------------------------------------------------------- statuses
def test_customer_statuses_counts_only_valid_unconsumed_stamps() -> None:
    r = rule(expiry=30)
    stamps = stamps_for("c1", [40, 20, 10, 5]) + stamps_for("c2", [1])
    red = Redemption(
        id="x",
        customer_id="c1",
        rule_id="r",
        created_at=NOW - timedelta(days=4),
        stamps_consumed=1,
        stamp_ids="c1_s1",
    )
    out = insights.customer_statuses([cust("c1"), cust("c2"), cust("c3")], stamps, [red], r, NOW)
    by_id = {s.customer.id: s for s in out}
    assert [s.id for s in by_id["c1"].valid] == ["c1_s2", "c1_s3"]  # s0 expired, s1 redeemed
    assert by_id["c2"].count == 1
    assert by_id["c3"].count == 0 and not by_id["c3"].reward_available
    assert insights.reward_ready_ids(out) == set()


def test_customer_statuses_respects_carry_over_and_reward_counts() -> None:
    r = rule(required=2, carry=False)
    stamps = stamps_for("c1", [3, 2, 1]) + stamps_for("c1", [9], rid="old")
    (status,) = insights.customer_statuses([cust("c1")], stamps, [], r, NOW)
    assert status.count == 3
    assert status.reward_available and status.rewards_available == 1
    assert insights.reward_ready_ids([status]) == {"c1"}


# --------------------------------------------------------------------------- expiring
def test_expiring_stamps_without_expiry_rule_is_empty() -> None:
    assert insights.expiring_stamps(stamps_for("c1", [500]), rule(expiry=None), NOW) == []


def test_expiring_stamps_uses_bogota_calendar_days() -> None:
    r = rule(expiry=10)
    # Window: today (Dec 18) .. Dec 25 in Bogota. Expiry = created + 10 days.
    inside = Stamp(  # expires 2026-12-26 04:30 UTC = Dec 25 23:30 Bogota
        id="in",
        customer_id="c",
        rule_id="r",
        created_at=datetime(2026, 12, 16, 4, 30, tzinfo=UTC),
        auth_code_id="a",
    )
    outside = Stamp(  # expires 2026-12-26 05:30 UTC = Dec 26 00:30 Bogota
        id="out",
        customer_id="c",
        rule_id="r",
        created_at=datetime(2026, 12, 16, 5, 30, tzinfo=UTC),
        auth_code_id="a",
    )
    already = stamps_for("c", [10])[0]  # expires exactly now: already expired
    assert [s.id for s in insights.expiring_stamps([outside, inside, already], r, NOW)] == ["in"]
    assert insights.expiring_stamps([inside], r, NOW, within_days=6) == []


def test_expiring_stamps_window_zero_means_today_only() -> None:
    r = rule(expiry=10)
    today = stamps_for("c", [9.8])  # expires in ~5 h, still Dec 18 in Bogota
    tomorrow = stamps_for("d", [9])
    assert len(insights.expiring_stamps(today + tomorrow, r, NOW, within_days=0)) == 1
    with pytest.raises(ValueError):
        insights.expiring_stamps(today, r, NOW, within_days=-1)


# --------------------------------------------------------------------------- messages
def test_one_away_message_matches_the_expected_text() -> None:
    assert (
        insights.one_away_message("Ana", "Corte gratis", BIZ)
        == "Hola Ana, te falta 1 sello para tu Corte gratis en Barbería X. ¡Te esperamos!"
    )


def test_messages_are_cleaned_and_capped() -> None:
    msg = insights.comeback_message("Ana\n\t", "Biz" + "x" * 600)
    assert "\n" not in msg and len(msg) <= 500


def test_comeback_message_with_and_without_progress() -> None:
    plain = insights.comeback_message("Ana", BIZ)
    assert plain == "Hola Ana, hace rato no te vemos en Barbería X. ¡Te esperamos pronto!"
    full = insights.comeback_message("Ana", BIZ, have=3, required=5, reward="Corte gratis")
    assert "Llevas 3 de 5 sellos para tu Corte gratis." in full


# --------------------------------------------------------------------------- candidates
def _cands(customers, stamps, r=None, redemptions=(), **kw):
    return insights.reminder_candidates(
        customers, stamps, list(redemptions), r or rule(), BIZ, NOW, **kw
    )


def test_one_stamp_away_reminder_with_prefilled_link() -> None:
    groups = _cands([cust("c1")], stamps_for("c1", [40, 30, 20, 10]))
    assert groups.total == 1 and not groups.reward_ready and not groups.expiring
    (item,) = groups.one_away
    assert item.kind is ReminderKind.ONE_AWAY
    assert item.reason == "Lleva 4 de 5 sellos."
    assert item.message.startswith("Hola Ana, te falta 1 sello para tu Corte gratis")
    assert item.link.startswith("https://wa.me/573000000001?text=Hola%20Ana%2C%20")
    assert text_of(item.link) == item.message
    assert groups.group(ReminderKind.ONE_AWAY) == groups.one_away


def test_no_consent_customers_are_never_suggested() -> None:
    c = cust("c1", consent=False)
    groups = _cands([c], stamps_for("c1", [4, 3, 2, 1, 0.5]))
    assert groups.total == 0


@pytest.mark.parametrize("ages", [[], [3], [3, 2]])
def test_customers_far_from_the_reward_get_nothing(ages) -> None:
    assert _cands([cust("c1")], stamps_for("c1", ages)).total == 0


def test_reward_ready_singular_and_plural() -> None:
    customers = [cust("c1"), cust("c2", "Beto", "+573000000002")]
    stamps = stamps_for("c1", [5, 4, 3, 2, 1]) + stamps_for("c2", list(range(10, 0, -1)))
    groups = _cands(customers, stamps)
    assert [r.customer.id for r in groups.reward_ready] == ["c1", "c2"]  # sorted by name
    assert groups.reward_ready[0].reason == "Tiene 1 premio sin canjear."
    assert groups.reward_ready[1].reason == "Tiene 2 premios sin canjear."
    assert "¡ya tienes tu Corte gratis en Barbería X!" in groups.reward_ready[0].message
    assert "cuando quieras" in groups.reward_ready[0].message
    assert groups.group(ReminderKind.REWARD_READY) == groups.reward_ready


def test_reward_ready_takes_priority_and_mentions_expiry() -> None:
    r = rule(expiry=30)
    groups = _cands([cust("c1")], stamps_for("c1", [27, 20, 10, 5, 1]), r)
    assert not groups.expiring and len(groups.reward_ready) == 1
    item = groups.reward_ready[0]
    assert "21/12/2026" in item.reason and "antes del 21/12/2026" in item.message


def test_expiring_group_same_day_and_range() -> None:
    r = rule(expiry=30)
    customers = [cust("c1"), cust("c2", "Beto", "+573000000002")]
    stamps = stamps_for("c1", [27.2, 27.1]) + stamps_for("c2", [29, 25])
    groups = _cands(customers, stamps, r)
    assert [i.customer.id for i in groups.expiring] == ["c2", "c1"]  # soonest expiry first
    beto, ana = groups.expiring
    assert beto.reason == "2 sellos por vencer (desde el 19/12/2026); lleva 2 de 5."
    assert "que vencen a partir del 19/12/2026" in beto.message
    assert ana.reason == "2 sellos por vencer (el 21/12/2026); lleva 2 de 5."
    assert "que vencen el 21/12/2026" in ana.message
    assert groups.group(ReminderKind.EXPIRING) == groups.expiring


def test_single_expiring_stamp_wording_and_priority_over_one_away() -> None:
    r = rule(expiry=30)
    groups = _cands([cust("c1")], stamps_for("c1", [25, 10, 5, 1]), r)
    assert not groups.one_away
    (item,) = groups.expiring
    assert "tienes 1 sello en Barbería X que vence el 23/12/2026" in item.message
    assert "Llevas 4 de 5 para tu Corte gratis" in item.message


def test_window_parameter_controls_expiring_group() -> None:
    r = rule(expiry=30)
    stamps = stamps_for("c1", [20])
    assert _cands([cust("c1")], stamps, r).total == 0
    assert len(_cands([cust("c1")], stamps, r, within_days=10).expiring) == 1


def test_expired_and_redeemed_stamps_do_not_count() -> None:
    r = rule(expiry=30)
    expired = _cands([cust("c1")], stamps_for("c1", [45, 26.5, 20, 10]), r)
    assert expired.total == 1 and expired.expiring  # only 3 valid; the oldest is expiring
    stamps = stamps_for("c1", [9, 8, 7, 6, 5, 4, 3, 2, 1])
    red = Redemption(
        id="x",
        customer_id="c1",
        rule_id="r",
        created_at=NOW,
        stamps_consumed=5,
        stamp_ids=";".join(s.id for s in stamps[:5]),
    )
    groups = _cands([cust("c1")], stamps, rule(expiry=None), [red])
    assert [i.kind for i in groups.one_away] == [ReminderKind.ONE_AWAY]


def test_rule_without_expiry_never_reports_expiring() -> None:
    groups = _cands([cust("c1")], stamps_for("c1", [900, 800]), rule(required=3, expiry=None))
    assert not groups.expiring and len(groups.one_away) == 1


def test_single_stamp_rule_never_offers_one_away() -> None:
    r = rule(required=1, expiry=None)
    assert _cands([cust("c1")], [], r).total == 0
    assert len(_cands([cust("c1")], stamps_for("c1", [1]), r).reward_ready) == 1


def test_statuses_match_the_service_progress(barber, repo, clock) -> None:
    for i in range(1, 4):
        barber.register_customer(f"Cliente {i}", f"300000000{i}", True)
    for i, n in ((1, 5), (2, 4), (3, 1)):
        customer = barber.find_customer(f"300000000{i}")
        for j in range(n):
            repo.add_stamp(
                Stamp(
                    id=f"s{i}{j}",
                    customer_id=customer.id,
                    rule_id=barber.get_active_rule().id,
                    created_at=clock() - timedelta(days=j * 2),
                    auth_code_id="a",
                )
            )
    rule_ = barber.get_active_rule()
    statuses = insights.customer_statuses(
        repo.list_customers(), repo.list_stamps(), repo.list_redemptions(), rule_, clock()
    )
    for status in statuses:
        progress = barber.get_progress(status.customer.phone_e164)
        assert status.count == progress.valid_stamps
        assert status.reward_available == progress.reward_available
    groups = insights.reminder_candidates(
        repo.list_customers(),
        repo.list_stamps(),
        repo.list_redemptions(),
        rule_,
        "Barbería Test",
        clock(),
    )
    assert [r.customer.first_name for r in groups.reward_ready] == ["Cliente"]
    assert len(groups.one_away) == 1 and groups.total == 2
