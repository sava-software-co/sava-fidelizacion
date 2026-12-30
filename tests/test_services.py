from __future__ import annotations

from datetime import timedelta

import pytest

from sava_loyalty.codes import hash_code
from sava_loyalty.models import Business, LoyaltyRule
from sava_loyalty.repository import InMemoryRepository
from sava_loyalty.services import (
    CustomerNotFoundError,
    LoyaltyService,
    Reason,
)
from tests.conftest import PEPPER, STAFF_PIN, FrozenClock

PHONE = "300 123 4567"


def join(svc: LoyaltyService, phone: str = PHONE, name: str = "Ana Pérez"):
    res = svc.register_customer(name, phone, data_consent=True)
    assert res.ok, res.message
    return res.customer


def stamp(svc: LoyaltyService, phone: str = PHONE, amount: int | None = None):
    code, _ = svc.generate_auth_code("Carlos", amount)
    return svc.register_stamp(phone, code, staff_label="Carlos")


# ------------------------------------------------------------------ customers
def test_customer_requires_consent(barber: LoyaltyService) -> None:
    res = barber.register_customer("Ana", PHONE, data_consent=False)
    assert not res.ok and res.reason is Reason.SIN_CONSENTIMIENTO
    assert barber.find_customer(PHONE) is None


def test_customer_registration_rules(barber: LoyaltyService) -> None:
    c = join(barber)
    assert c.phone_e164 == "+573001234567" and c.data_consent and c.consent_at is not None
    assert barber.register_customer("Otra", "3001234567", True).reason is Reason.YA_REGISTRADO
    assert barber.register_customer("Ana", "6012345678", True).reason is Reason.TELEFONO_INVALIDO
    assert barber.register_customer("  ", "3009999999", True).reason is Reason.NOMBRE_INVALIDO
    assert barber.find_customer("+57 300 123 4567") == c
    assert barber.find_customer("garbage") is None


# ------------------------------------------------------------------ codes
def test_code_is_six_digits_hashed_and_single_use(barber, repo, clock) -> None:
    join(barber)
    code, auth = barber.generate_auth_code("Carlos")
    assert len(code) == 6 and code.isdigit()
    assert code not in str(auth.to_row())  # only the hash is stored
    assert auth.code_hash == hash_code(code, PEPPER)
    assert barber.register_stamp(PHONE, code).ok
    clock.advance(hours=21)
    again = barber.register_stamp(PHONE, code)
    assert not again.ok and again.reason is Reason.CODIGO_USADO


def test_code_expires_after_ttl_by_one_second(barber, clock) -> None:
    join(barber)
    code, _ = barber.generate_auth_code()
    clock.advance(minutes=10)  # exactly at the limit: still valid
    assert barber.register_stamp(PHONE, code).ok
    code2, _ = barber.generate_auth_code()
    clock.advance(minutes=10, seconds=1)
    res = barber.register_stamp(PHONE, code2)
    assert res.reason is Reason.CODIGO_VENCIDO


def test_invalid_codes(barber) -> None:
    join(barber)
    assert barber.register_stamp(PHONE, "000000").reason is Reason.CODIGO_INVALIDO
    assert barber.register_stamp(PHONE, "12ab56").reason is Reason.CODIGO_INVALIDO
    assert barber.register_stamp(PHONE, "").reason is Reason.CODIGO_INVALIDO


def test_amount_is_typed_by_staff_when_generating_the_code(perfume) -> None:
    join(perfume)
    with pytest.raises(ValueError, match="50.000"):
        perfume.generate_auth_code("Caja", 49_999)
    with pytest.raises(ValueError):
        perfume.generate_auth_code("Caja")  # purchase rule: staff must type the amount
    code, auth = perfume.generate_auth_code("Caja", 50_000)
    assert auth.amount_cop == 50_000
    result = perfume.register_stamp(PHONE, code)  # the customer types only the code
    assert result.ok and result.stamp.amount_cop == 50_000


def test_customer_cannot_pass_an_amount(perfume) -> None:
    join(perfume)
    code, _ = perfume.generate_auth_code("Caja", 60_000)
    with pytest.raises(TypeError):
        perfume.register_stamp(PHONE, code, 999_999)  # type: ignore[misc]


def test_visit_rule_codes_carry_no_amount(barber) -> None:
    _, auth = barber.generate_auth_code("Caja", 80_000)
    assert auth.amount_cop is None


def test_failed_attempt_does_not_burn_the_code(perfume, clock) -> None:
    code, _ = perfume.generate_auth_code("Caja", 50_000)
    assert perfume.register_stamp(PHONE, code).reason is Reason.CLIENTE_NO_REGISTRADO
    join(perfume)
    assert perfume.register_stamp(PHONE, code).ok


def test_generated_codes_are_unique(barber) -> None:
    codes = {barber.generate_auth_code()[0] for _ in range(200)}
    assert len(codes) == 200


# ------------------------------------------------------------------ stamping rules
def test_unknown_phone_and_invalid_phone(barber) -> None:
    code, _ = barber.generate_auth_code()
    assert barber.register_stamp("3009999999", code).reason is Reason.CLIENTE_NO_REGISTRADO
    assert barber.register_stamp("123", code).reason is Reason.TELEFONO_INVALIDO


def test_revoked_consent_blocks_stamps(barber, repo) -> None:
    import dataclasses

    c = join(barber)
    repo._data["customers"][0]["data_consent"] = False
    assert barber.register_stamp(PHONE, barber.generate_auth_code()[0]).reason is (
        Reason.SIN_CONSENTIMIENTO
    )
    assert dataclasses.replace(c, data_consent=False).data_consent is False


def test_a_new_code_always_earns_its_stamp_even_minutes_later(barber, clock) -> None:
    join(barber)
    assert stamp(barber).ok
    clock.advance(minutes=3)
    assert stamp(barber).ok  # second purchase, second code: second stamp


def test_code_closes_once_used(barber) -> None:
    join(barber)
    plain, auth = barber.generate_auth_code("Caja", None)
    assert barber.code_is_open(auth.id)
    assert barber.register_stamp(PHONE, plain).ok
    assert not barber.code_is_open(auth.id)
    assert barber.register_stamp(PHONE, plain).reason is Reason.CODIGO_USADO
    assert not barber.code_is_open("missing")


def test_stamp_allowed_at_exactly_20h(barber, clock) -> None:
    join(barber)
    assert stamp(barber).ok
    clock.advance(hours=20)
    assert stamp(barber).ok


@pytest.mark.parametrize(("amount", "ok"), [(49_999, False), (50_000, True), (120_000, True)])
def test_purchase_minimum_boundary(perfume, amount, ok) -> None:
    join(perfume)
    if not ok:
        with pytest.raises(ValueError, match=r"\$50\.000"):
            stamp(perfume, amount=amount)
    else:
        res = stamp(perfume, amount=amount)
        assert res.ok and res.stamp.amount_cop == amount


def test_purchase_requires_amount_and_int(perfume) -> None:
    join(perfume)
    with pytest.raises(ValueError):
        stamp(perfume, amount=None)
    with pytest.raises(TypeError):
        stamp(perfume, amount=50_000.0)  # type: ignore[arg-type]


def test_visit_rule_ignores_amount(barber) -> None:
    join(barber)
    assert stamp(barber, amount=99_000).stamp.amount_cop is None


def test_no_rule_configured(service) -> None:
    assert service.get_active_rule() is None
    assert service.register_stamp(PHONE, "123456").reason is Reason.SIN_REGLA
    assert service.redeem_reward(PHONE, STAFF_PIN).reason is Reason.SIN_REGLA
    with pytest.raises(ValueError):
        service.get_progress(PHONE)


def test_receipt_is_not_an_invoice(barber) -> None:
    join(barber)
    assert "Comprobante de fidelización, no es factura" in stamp(barber).receipt


# ------------------------------------------------------------------ progress & expiry
def fill(svc: LoyaltyService, clock: FrozenClock, n: int, gap_hours: float = 24) -> None:
    for _ in range(n):
        assert stamp(svc).ok
        clock.advance(hours=gap_hours)


def test_progress_counts(barber, clock) -> None:
    join(barber)
    fill(barber, clock, 3)
    p = barber.get_progress(PHONE)
    assert (p.valid_stamps, p.remaining, p.reward_available, p.filled) == (3, 2, False, 3)
    assert p.next_expiry is not None


def test_get_progress_unknown_customer(barber) -> None:
    with pytest.raises(CustomerNotFoundError):
        barber.get_progress("3009999999")


def test_stamps_expire_exactly_at_boundary(barber, clock) -> None:
    join(barber)
    assert stamp(barber).ok
    first = clock.now
    clock.now = first + timedelta(days=120) - timedelta(seconds=1)
    assert barber.get_progress(PHONE).valid_stamps == 1
    clock.now = first + timedelta(days=120)
    p = barber.get_progress(PHONE)
    assert p.valid_stamps == 0 and p.next_expiry is None


def test_no_expiry_when_none(service, clock) -> None:
    business = Business(id="b3", name="Sin vencimiento")
    service.save_business(business)
    service.create_rule(
        business,
        rule_type="visit",
        stamps_required=3,
        reward_description="Premio",
        stamp_expiry_days=None,
    )
    join(service)
    assert stamp(service).ok
    clock.advance(days=3000)
    p = service.get_progress(PHONE)
    assert p.valid_stamps == 1 and p.next_expiry is None


# ------------------------------------------------------------------ redemption
def test_redeem_requires_pin_and_stamps(barber, clock) -> None:
    join(barber)
    fill(barber, clock, 4)
    assert barber.redeem_reward(PHONE, "0000").reason is Reason.PIN_INVALIDO
    assert barber.redeem_reward(PHONE, STAFF_PIN).reason is Reason.SIN_PREMIO
    assert barber.redeem_reward("3009999999", STAFF_PIN).reason is Reason.CLIENTE_NO_REGISTRADO
    assert barber.redeem_reward("12", STAFF_PIN).reason is Reason.TELEFONO_INVALIDO


def test_redeem_consumes_exactly_required_oldest_first(barber, clock, repo) -> None:
    join(barber)
    fill(barber, clock, 7)  # 7 valid stamps, 5 required
    ordered = sorted(repo.list_stamps(), key=lambda s: s.created_at)
    res = barber.redeem_reward(PHONE, STAFF_PIN, "Carlos")
    assert res.ok and res.redemption.stamps_consumed == 5
    assert res.redemption.stamp_id_list == [s.id for s in ordered[:5]]  # FIFO
    assert res.progress.valid_stamps == 2 and not res.progress.reward_available
    assert "Corte gratis" in res.receipt and "no es factura" in res.receipt
    assert barber.redeem_reward(PHONE, STAFF_PIN).reason is Reason.SIN_PREMIO


def test_two_rewards_available(barber, clock) -> None:
    join(barber)
    fill(barber, clock, 10)
    assert barber.get_progress(PHONE).rewards_available == 2


def test_expired_stamps_do_not_count_for_redeem(barber, clock) -> None:
    join(barber)
    fill(barber, clock, 5, gap_hours=24)
    clock.advance(days=130)
    assert barber.redeem_reward(PHONE, STAFF_PIN).reason is Reason.SIN_PREMIO


# ------------------------------------------------------------------ rule versioning
def test_edit_rule_creates_new_version_and_keeps_history(barber, clock, repo) -> None:
    join(barber)
    fill(barber, clock, 3)
    old = barber.get_active_rule()
    new = barber.edit_rule(stamps_required=4)
    assert new.version == old.version + 1 and barber.get_active_rule().id == new.id
    assert repo.get_rule(old.id).stamps_required == 5  # history untouched
    assert {s.rule_id for s in repo.list_stamps()} == {old.id}
    assert barber.get_progress(PHONE).valid_stamps == 3  # carry over by default


def test_edit_rule_without_carry_over_resets_old_stamps(barber, clock) -> None:
    join(barber)
    fill(barber, clock, 3)
    barber.edit_rule(carry_over=False)
    assert barber.get_progress(PHONE).valid_stamps == 0
    assert stamp(barber).ok
    assert barber.get_progress(PHONE).valid_stamps == 1


def test_edit_rule_validation_and_requirements(barber, clock) -> None:
    with pytest.raises(ValueError):
        barber.edit_rule(rule_type="purchase")  # purchase needs min_purchase_cop
    assert barber.get_active_rule().version == 1  # failed edit left nothing behind
    empty = LoyaltyService(InMemoryRepository(), clock, staff_pin="a", code_pepper="b")
    with pytest.raises(ValueError):
        empty.edit_rule(stamps_required=3)  # business not configured
    with pytest.raises(ValueError):
        empty.generate_auth_code()


@pytest.mark.parametrize(
    "fields",
    [
        {"rule_type": "other"},
        {"stamps_required": 0},
        {"stamps_required": True},
        {"min_hours_between_stamps": -1},
        {"stamp_expiry_days": 0},
        {"min_purchase_cop": 100},  # not allowed on a visit rule
        {"reward_description": "   "},
    ],
)
def test_rule_validation(fields) -> None:
    from tests.conftest import START

    base = {
        "id": "r",
        "business_id": "b",
        "version": 1,
        "created_at": START,
        "rule_type": "visit",
        "stamps_required": 5,
        "reward_description": "Premio",
    }
    with pytest.raises(ValueError):
        LoyaltyRule(**{**base, **fields})


@pytest.mark.parametrize(
    "fields",
    [
        {"name": " "},
        {"primary_color": "blue"},
        {"primary_color": "#GGGGGG"},
        {"payment_url": "javascript:alert(1)"},
        {"data_policy_url": "ftp://x.com"},
        {"whatsapp": "123"},
        {"code_ttl_minutes": 0},
    ],
)
def test_business_validation(fields) -> None:
    with pytest.raises(ValueError):
        Business(**{"id": "b", "name": "Negocio", **fields})


def test_business_normalizes() -> None:
    b = Business(id="b", name="  Mi   Barbería ", primary_color="#aabbcc", whatsapp="300 111 2222")
    assert (b.name, b.primary_color, b.whatsapp) == ("Mi Barbería", "#AABBCC", "+573001112222")


def test_payment_link_outside_sava_is_never_saved(clock) -> None:
    repo = InMemoryRepository()
    svc = LoyaltyService(repo, clock, staff_pin="x", code_pepper="y")
    with pytest.raises(ValueError, match="hecha por SAVA"):
        svc.save_business(
            Business(id="b", name="Café", payment_url="https://pagos-falsos.co/bre-b")
        )
    assert repo.get_business() is None
