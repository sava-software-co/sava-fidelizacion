"""Ley 1581 deletion and the PIN-confirmed counter stamp."""

from __future__ import annotations

from datetime import timedelta

import pytest

from sava_loyalty.models import AuthCode, Customer, Redemption, Stamp
from sava_loyalty.repository import DeletionCounts, purge_customer
from sava_loyalty.services import PIN_AUTH, LoyaltyService, Reason
from tests.conftest import STAFF_PIN, START, FrozenClock
from tests.test_repository import any_repo, make_customer  # noqa: F401 - fixture reuse


def _stamp(sid: str, cid: str) -> Stamp:
    return Stamp(id=sid, customer_id=cid, rule_id="r1", created_at=START, auth_code_id="a1")


# ---------------------------------------------------------------- repository
def test_purge_customer_removes_rows_and_unlinks_codes() -> None:
    data = {
        "customers": [{"id": "c1"}, {"id": "c2"}],
        "stamps": [{"id": "s1", "customer_id": "c1"}, {"id": "s2", "customer_id": "c2"}],
        "redemptions": [{"id": "r1", "customer_id": "c1"}],
        "auth_codes": [{"id": "a1", "used_by_customer_id": "c1"}, {"id": "a2"}],
    }
    counts = purge_customer(data, "c1")
    assert counts == DeletionCounts(customers=1, stamps=1, redemptions=1, auth_codes_unlinked=1)
    assert data["customers"] == [{"id": "c2"}]
    assert data["stamps"] == [{"id": "s2", "customer_id": "c2"}]
    assert data["redemptions"] == []
    assert data["auth_codes"][0]["used_by_customer_id"] == ""
    assert purge_customer(data, "nobody") == DeletionCounts()


def test_every_backend_deletes_customer_and_history(any_repo) -> None:  # noqa: F811
    ana = make_customer()
    beto = Customer(
        id="c2",
        name="Beto",
        phone_e164="+573009998877",
        created_at=START,
        data_consent=True,
        consent_at=START,
    )
    any_repo.add_customer(ana)
    any_repo.add_customer(beto)
    any_repo.add_auth_code(
        AuthCode(
            id="a1",
            code_hash="h",
            created_at=START,
            expires_at=START + timedelta(minutes=5),
            used_at=START,
            used_by_customer_id="c1",
        )
    )
    for sid in ("s1", "s2"):
        any_repo.add_stamp(_stamp(sid, "c1"))
    any_repo.add_stamp(_stamp("s3", "c2"))
    any_repo.add_redemption(
        Redemption(
            id="red1",
            customer_id="c1",
            rule_id="r1",
            created_at=START,
            stamps_consumed=2,
            stamp_ids="s1;s2",
        )
    )

    counts = any_repo.delete_customer("c1")

    assert (counts.customers, counts.stamps, counts.redemptions) == (1, 2, 1)
    assert counts.auth_codes_unlinked == 1
    assert [c.id for c in any_repo.list_customers()] == ["c2"]
    assert [s.id for s in any_repo.list_stamps()] == ["s3"]
    assert any_repo.list_redemptions() == []
    assert any_repo.get_auth_code_by_hash("h").used_by_customer_id == ""
    assert any_repo.delete_customer("c1") == DeletionCounts()


def test_github_deletion_is_a_single_commit() -> None:
    from sava_loyalty.github_store import GitHubRepository
    from tests.test_github_store import FakeClient

    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    repo.add_customer(make_customer())
    repo.add_stamp(_stamp("s1", "c1"))
    before = client.puts
    repo.delete_customer("c1")
    assert client.puts == before + 1
    assert repo.list_customers() == []


# ---------------------------------------------------------------- service: deletion
def _register(svc: LoyaltyService, phone: str = "3001234567", name: str = "Ana Ruiz"):
    res = svc.register_customer(name, phone, True)
    assert res.ok
    return res.customer


def test_delete_customer_removes_everything(barber: LoyaltyService, clock: FrozenClock) -> None:
    _register(barber)
    _register(barber, "3009998877", "Beto")
    for _ in range(5):
        assert barber.stamp_with_pin("3001234567", STAFF_PIN).ok
        clock.advance(hours=21)
    assert barber.redeem_reward("3001234567", STAFF_PIN).ok
    assert barber.stamp_with_pin("3001234567", STAFF_PIN).ok

    customer, stamps, redemptions = barber.deletion_preview("300 123 4567")
    assert (customer.name, stamps, redemptions) == ("Ana Ruiz", 6, 1)

    res = barber.delete_customer("300 123 4567")
    assert res.ok
    assert (res.name, res.stamps_deleted, res.redemptions_deleted) == ("Ana Ruiz", 6, 1)
    assert barber.find_customer("3001234567") is None
    assert barber.deletion_preview("3001234567") is None
    assert barber.find_customer("3009998877") is not None
    # the phone can register again from zero
    _register(barber)
    assert barber.get_progress("3001234567").valid_stamps == 0


@pytest.mark.parametrize(
    ("phone", "reason"),
    [("123", Reason.TELEFONO_INVALIDO), ("3005550000", Reason.CLIENTE_NO_REGISTRADO)],
)
def test_delete_customer_failures(barber: LoyaltyService, phone: str, reason: Reason) -> None:
    res = barber.delete_customer(phone)
    assert not res.ok
    assert res.reason == reason


# ---------------------------------------------------------------- service: PIN stamp
def test_stamp_with_pin_records_pin_auth_and_label(barber: LoyaltyService) -> None:
    _register(barber)
    res = barber.stamp_with_pin("3001234567", STAFF_PIN, staff_label=" Laura ")
    assert res.ok
    assert res.stamp.auth_code_id == PIN_AUTH
    assert res.stamp.staff_label == "Laura"
    assert res.progress.valid_stamps == 1
    assert "no es factura" in res.receipt


def test_stamp_with_pin_rejects_wrong_pin_before_anything(barber: LoyaltyService) -> None:
    _register(barber)
    res = barber.stamp_with_pin("3001234567", "0000")
    assert res.reason == Reason.PIN_INVALIDO
    assert barber.get_progress("3001234567").valid_stamps == 0


def test_stamp_with_pin_keeps_the_rules(perfume: LoyaltyService, clock: FrozenClock) -> None:
    _register(perfume)
    assert perfume.stamp_with_pin("3001234567", STAFF_PIN, 49_999).reason == (
        Reason.MONTO_INSUFICIENTE
    )
    assert perfume.stamp_with_pin("3001234567", STAFF_PIN, 50_000).ok
    assert perfume.stamp_with_pin("3001234567", STAFF_PIN, 80_000).reason == Reason.MUY_PRONTO
    clock.advance(hours=21)
    assert perfume.stamp_with_pin("3001234567", STAFF_PIN, 80_000).ok
    assert perfume.stamp_with_pin("3005550000", STAFF_PIN, 80_000).reason == (
        Reason.CLIENTE_NO_REGISTRADO
    )
    assert perfume.stamp_with_pin("12", STAFF_PIN, 80_000).reason == Reason.TELEFONO_INVALIDO
    with pytest.raises(TypeError):
        perfume.stamp_with_pin("3001234567", STAFF_PIN, 80_000.0)  # type: ignore[arg-type]


def test_stamp_with_pin_without_rule(service: LoyaltyService) -> None:
    assert service.stamp_with_pin("3001234567", STAFF_PIN).reason == Reason.SIN_REGLA
