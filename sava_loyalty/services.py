"""Use cases of the loyalty program. No Streamlit imports; clock and secrets are injected."""

from __future__ import annotations

import dataclasses
import threading
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Self, TypeVar

from .auth import verify_pin
from .clock import Clock, format_bogota
from .codes import (
    build_auth_code,
    generate_plain_code,
    hash_code,
    is_code_expired,
    is_well_formed,
    stale_code_ids,
)
from .models import (
    AuthCode,
    Business,
    Customer,
    LoyaltyRule,
    Redemption,
    Stamp,
    new_id,
)
from .money import format_cop
from .phone import InvalidPhoneError, normalize_phone
from .points import (
    PointsBalance,
    TierProgress,
    tier_progress,
)
from .repository import (
    CodeAlreadyUsedError,
    CustomerExistsError,
    Repository,
    RewardAlreadyDeliveredError,
)
from .rules import (
    expires_at,
    is_too_soon,
    meets_minimum_purchase,
    next_allowed_at,
    points_balance_of,
    points_earned,
    valid_stamps,
)
from .sanitize import clean_text, is_payment_url
from .stamp_value import format_stamps

R = TypeVar("R")
RECEIPT_DISCLAIMER = "Comprobante de fidelización, no es factura."
MAX_REMEMBERED = 500  # finished operations kept in memory to recognise a double tap
PIN_AUTH = "pin"  # auth_code_id of stamps confirmed with the staff PIN instead of a one-time code


def _check_amount_type(amount_cop: object) -> None:
    if amount_cop is not None and (isinstance(amount_cop, bool) or not isinstance(amount_cop, int)):
        raise TypeError("amount_cop debe ser int (COP enteros).")


class Reason(StrEnum):
    CODIGO_INVALIDO = "CODIGO_INVALIDO"
    CODIGO_VENCIDO = "CODIGO_VENCIDO"
    CODIGO_USADO = "CODIGO_USADO"
    MONTO_INSUFICIENTE = "MONTO_INSUFICIENTE"
    MUY_PRONTO = "MUY_PRONTO"
    SIN_CONSENTIMIENTO = "SIN_CONSENTIMIENTO"
    TELEFONO_INVALIDO = "TELEFONO_INVALIDO"
    CLIENTE_NO_REGISTRADO = "CLIENTE_NO_REGISTRADO"
    SIN_REGLA = "SIN_REGLA"
    PIN_INVALIDO = "PIN_INVALIDO"
    SIN_PREMIO = "SIN_PREMIO"
    PREMIO_INVALIDO = "PREMIO_INVALIDO"
    NOMBRE_INVALIDO = "NOMBRE_INVALIDO"
    YA_REGISTRADO = "YA_REGISTRADO"


MESSAGES: dict[Reason, str] = {
    Reason.CODIGO_INVALIDO: "El código no existe. Revísalo e inténtalo de nuevo.",
    Reason.CODIGO_VENCIDO: "El código ya venció. Genera uno nuevo.",
    Reason.CODIGO_USADO: "Ese código ya fue usado.",
    Reason.MONTO_INSUFICIENTE: "El monto no alcanza el mínimo para ganar un sello.",
    Reason.MUY_PRONTO: "Ya se registró un sello hace poco. Aún no se puede sumar otro.",
    Reason.SIN_CONSENTIMIENTO: "El cliente no ha autorizado el tratamiento de sus datos.",
    Reason.TELEFONO_INVALIDO: "Ingresa un celular colombiano válido (10 dígitos, empieza por 3).",
    Reason.CLIENTE_NO_REGISTRADO: "Ese número aún no está registrado.",
    Reason.SIN_REGLA: "El negocio todavía no tiene una regla de fidelización activa.",
    Reason.PIN_INVALIDO: "PIN incorrecto.",
    Reason.SIN_PREMIO: "Aún no completa los sellos para el premio.",
    Reason.PREMIO_INVALIDO: "Elige uno de los premios del programa.",
    Reason.NOMBRE_INVALIDO: "Escribe el nombre del cliente.",
    Reason.YA_REGISTRADO: "Ese número ya está registrado.",
}


class CustomerNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class Progress:
    customer: Customer
    rule: LoyaltyRule
    valid_stamps: int
    stamps_required: int
    remaining: int
    reward_available: bool
    rewards_available: int
    next_expiry: datetime | None
    # Points rules: ``valid_stamps`` holds the points balance and ``stamps_required`` the cost of
    # the cheapest reward; ``tiers`` says how far the customer is from each reward.
    tiers: tuple[TierProgress, ...] = ()

    @property
    def filled(self) -> int:
        return min(self.valid_stamps, self.stamps_required)

    @property
    def is_points(self) -> bool:
        return self.rule.is_points

    @property
    def points(self) -> int:
        return self.valid_stamps if self.rule.is_points else 0

    @property
    def is_stamp_value(self) -> bool:
        return self.rule.is_stamp_value


@dataclass(frozen=True)
class _Result:
    ok: bool = False
    reason: Reason | None = None
    message: str = ""

    @classmethod
    def fail(cls, reason: Reason, message: str | None = None) -> Self:
        return cls(ok=False, reason=reason, message=message or MESSAGES[reason])


@dataclass(frozen=True)
class StampResult(_Result):
    stamp: Stamp | None = None
    progress: Progress | None = None
    receipt: str = ""


@dataclass(frozen=True)
class RedemptionResult(_Result):
    redemption: Redemption | None = None
    progress: Progress | None = None
    receipt: str = ""


@dataclass(frozen=True)
class CustomerResult(_Result):
    customer: Customer | None = None


@dataclass(frozen=True)
class DeletionResult(_Result):
    name: str = ""
    stamps_deleted: int = 0
    redemptions_deleted: int = 0


class LoyaltyService:
    def __init__(
        self,
        repo: Repository,
        clock: Clock,
        *,
        staff_pin: str | Callable[[str], bool],
        code_pepper: str,
    ) -> None:
        """``staff_pin`` is the plain PIN (single business) or a checker that answers whether a
        typed PIN is right (several businesses, where PINs are only stored as hashes)."""
        self._repo = repo
        self._clock = clock
        if callable(staff_pin):
            self._check_staff_pin: Callable[[str], bool] = staff_pin
        else:
            expected = staff_pin
            self._check_staff_pin = lambda candidate: verify_pin(candidate, expected)
        self._pepper = code_pepper
        self._lock = threading.RLock()
        self._finished: OrderedDict[str, object] = OrderedDict()

    def once(self, token: str, operation: Callable[[], R]) -> R:
        """Run ``operation`` once per ``token``. A double tap (or a page redrawn halfway through a
        save) sends the same token again and gets the first answer, so nothing is saved twice.
        Only operations that worked are remembered: a failed one can be tried again."""
        with self._lock:
            if token in self._finished:
                return self._finished[token]  # type: ignore[return-value]
            result = operation()
            if getattr(result, "ok", True):
                self._finished[token] = result
                while len(self._finished) > MAX_REMEMBERED:
                    self._finished.popitem(last=False)
            return result

    # ---------------------------------------------------------------- configuration
    def get_business(self) -> Business | None:
        return self._repo.get_business()

    def get_active_rule(self) -> LoyaltyRule | None:
        business = self._repo.get_business()
        if business is None or not business.active_rule_id:
            return None
        return self._repo.get_rule(business.active_rule_id)

    def save_business(self, business: Business) -> None:
        if business.payment_url and not is_payment_url(business.payment_url):
            raise ValueError(
                "El enlace de pago debe ser una página de pago hecha por SAVA. Pídela a SAVA Software."
            )
        with self._lock:
            self._repo.save_business(business)

    def create_rule(self, business: Business, **fields: object) -> LoyaltyRule:
        """Create the next version of a rule and make it the business's active rule."""
        with self._lock:
            versions = [r.version for r in self._repo.list_rules() if r.business_id == business.id]
            rule = LoyaltyRule(
                id=new_id("rule"),
                business_id=business.id,
                version=max(versions, default=0) + 1,
                created_at=self._clock(),
                **fields,  # type: ignore[arg-type]
            )
            self._repo.activate_rule(rule, dataclasses.replace(business, active_rule_id=rule.id))
            return rule

    def edit_rule(self, **changes: object) -> LoyaltyRule:
        """Editing never rewrites history: it creates version N+1 and activates it."""
        business = self._require_business()
        current = self.get_active_rule()
        if current is None:
            raise ValueError("No hay regla activa para editar.")
        base = {
            "rule_type": current.rule_type,
            "stamps_required": current.stamps_required,
            "reward_description": current.reward_description,
            "min_purchase_cop": current.min_purchase_cop,
            "min_hours_between_stamps": current.min_hours_between_stamps,
            "stamp_expiry_days": current.stamp_expiry_days,
            "carry_over": current.carry_over,
            "cop_per_point": current.cop_per_point,
            "tiers": current.tiers,
            "stamp_value_cop": current.stamp_value_cop,
            "max_stamps_per_purchase": current.max_stamps_per_purchase,
        }
        base.update(changes)
        if base["rule_type"] != "points":  # stamps rules carry no points fields
            base["cop_per_point"], base["tiers"] = None, ""
        if base["rule_type"] != "points" or base["stamp_value_cop"] is None:
            base["stamp_value_cop"], base["max_stamps_per_purchase"] = None, None
        if all(getattr(current, name) == value for name, value in base.items()):
            return current  # nothing changed (or a double tap): no extra version
        return self.create_rule(business, **base)

    def _require_business(self) -> Business:
        business = self._repo.get_business()
        if business is None:
            raise ValueError("El negocio aún no está configurado.")
        return business

    # ---------------------------------------------------------------- customers
    def find_customer(self, phone: str) -> Customer | None:
        try:
            return self._repo.get_customer_by_phone(normalize_phone(phone))
        except InvalidPhoneError:
            return None

    def register_customer(self, name: str, phone: str, data_consent: bool) -> CustomerResult:
        if not data_consent:
            return CustomerResult.fail(Reason.SIN_CONSENTIMIENTO)
        try:
            phone_e164 = normalize_phone(phone)
        except InvalidPhoneError:
            return CustomerResult.fail(Reason.TELEFONO_INVALIDO)
        clean_name = clean_text(name, max_len=80)
        if not clean_name:
            return CustomerResult.fail(Reason.NOMBRE_INVALIDO)
        with self._lock:
            if self._repo.get_customer_by_phone(phone_e164):
                return CustomerResult.fail(Reason.YA_REGISTRADO)
            now = self._clock()
            customer = Customer(
                id=new_id("cus"),
                name=clean_name,
                phone_e164=phone_e164,
                created_at=now,
                data_consent=True,
                consent_at=now,
            )
            try:
                self._repo.add_customer(customer)
            except CustomerExistsError:
                return CustomerResult.fail(Reason.YA_REGISTRADO)
        return CustomerResult(ok=True, customer=customer)

    def deletion_preview(self, phone: str) -> tuple[Customer, int, int] | None:
        """Customer plus how many stamps and redemptions a deletion would remove."""
        customer = self.find_customer(phone)
        if customer is None:
            return None
        stamps = len(self._repo.list_stamps(customer.id))
        redemptions = len(self._repo.list_redemptions(customer.id))
        return customer, stamps, redemptions

    def delete_customer(self, phone: str) -> DeletionResult:
        """Ley 1581 deletion request: remove the customer, their stamps and redemptions for good.

        The UI must ask for an explicit confirmation before calling this.
        """
        try:
            phone_e164 = normalize_phone(phone)
        except InvalidPhoneError:
            return DeletionResult.fail(Reason.TELEFONO_INVALIDO)
        with self._lock:
            customer = self._repo.get_customer_by_phone(phone_e164)
            if customer is None:
                return DeletionResult.fail(Reason.CLIENTE_NO_REGISTRADO)
            counts = self._repo.delete_customer(customer.id)
        return DeletionResult(
            ok=True,
            name=customer.name,
            stamps_deleted=counts.stamps,
            redemptions_deleted=counts.redemptions,
        )

    # ---------------------------------------------------------------- codes & stamps
    def generate_auth_code(
        self, staff_label: str = "", amount_cop: int | None = None
    ) -> tuple[str, AuthCode]:
        """Staff creates a one-time code. For purchase rules the staff types the amount here, so
        the code carries it and the customer only types the six digits.

        Raises ``ValueError`` (Spanish message) when the amount does not meet the rule minimum.
        """
        _check_amount_type(amount_cop)
        business = self._require_business()
        label = clean_text(staff_label, max_len=40)
        rule = self.get_active_rule()
        if rule is not None and rule.needs_amount:
            if not meets_minimum_purchase(rule, amount_cop):
                raise ValueError(_minimum_message(rule))
        else:
            amount_cop = None
        with self._lock:
            now = self._clock()
            existing = self._repo.list_auth_codes()
            taken = {c.code_hash for c in existing}
            stale = stale_code_ids(existing, now)  # cleaned up in the same write
            for _ in range(50):
                plain = generate_plain_code()
                if hash_code(plain, self._pepper) not in taken:
                    code = build_auth_code(
                        plain, self._pepper, now, business.code_ttl_minutes, label, amount_cop
                    )
                    self._repo.add_auth_code(code, prune_ids=stale)
                    return plain, code
        raise RuntimeError("No fue posible generar un código único.")

    def stamp_with_pin(
        self,
        phone: str,
        staff_pin: str,
        amount_cop: int | None = None,
        staff_label: str = "",
    ) -> StampResult:
        """Counter flow: the employee confirms each stamp with the staff PIN (no one-time code)."""
        _check_amount_type(amount_cop)
        if not self._check_staff_pin(staff_pin):
            return StampResult.fail(Reason.PIN_INVALIDO)
        return self._stamp(phone, amount_cop, staff_label, code=None)

    def code_is_open(self, code_id: str) -> bool:
        """True while a generated code can still be used (not used yet, not expired)."""
        now = self._clock()
        for code in self._repo.list_auth_codes():
            if code.id == code_id:
                return code.used_at is None and not is_code_expired(code, now)
        return False

    def register_stamp(self, phone: str, code: str, *, staff_label: str = "") -> StampResult:
        """Customer flow: the customer types the one-time code the counter generated. The purchase
        amount comes from the code (typed by staff), never from the customer."""
        return self._stamp(phone, None, staff_label, code=code)

    def _stamp(
        self,
        phone: str,
        amount_cop: int | None,
        staff_label: str,
        *,
        code: str | None,
    ) -> StampResult:
        rule = self.get_active_rule()
        if rule is None:
            return StampResult.fail(Reason.SIN_REGLA)
        try:
            phone_e164 = normalize_phone(phone)
        except InvalidPhoneError:
            return StampResult.fail(Reason.TELEFONO_INVALIDO)
        with self._lock:
            customer = self._repo.get_customer_by_phone(phone_e164)
            if customer is None:
                return StampResult.fail(Reason.CLIENTE_NO_REGISTRADO)
            if not customer.data_consent:
                return StampResult.fail(Reason.SIN_CONSENTIMIENTO)

            now = self._clock()
            auth: AuthCode | None = None
            if code is not None:
                if not is_well_formed(code):
                    return StampResult.fail(Reason.CODIGO_INVALIDO)
                auth = self._repo.get_auth_code_by_hash(hash_code(code, self._pepper))
                if auth is None:
                    return StampResult.fail(Reason.CODIGO_INVALIDO)
                if auth.used_at is not None:
                    return StampResult.fail(Reason.CODIGO_USADO)
                if is_code_expired(auth, now):
                    return StampResult.fail(Reason.CODIGO_VENCIDO)
                amount_cop = auth.amount_cop

            if not meets_minimum_purchase(rule, amount_cop):
                return StampResult.fail(Reason.MONTO_INSUFICIENTE, _minimum_message(rule))

            # A fresh one-time code means staff saw a new purchase: it always earns its stamp,
            # even minutes after the last one. The waiting time only guards the PIN shortcut.
            stamps = self._repo.list_stamps(customer.id) if auth is None else []
            last = max((s.created_at for s in stamps), default=None)
            if auth is None and is_too_soon(last, rule, now):
                allowed = next_allowed_at(last, rule)
                when = format_bogota(allowed) if allowed else ""
                return StampResult.fail(
                    Reason.MUY_PRONTO, f"Ya tiene un sello reciente. Podrá sumar otro desde {when}."
                )

            stamp = Stamp(
                id=new_id("stp"),
                customer_id=customer.id,
                rule_id=rule.id,
                created_at=now,
                auth_code_id=auth.id if auth is not None else PIN_AUTH,
                amount_cop=amount_cop if rule.needs_amount else None,
                staff_label=clean_text(staff_label, max_len=40),
                points=points_earned(rule, amount_cop),
            )
            if auth is None:
                self._repo.add_stamp(stamp)
            else:
                used = dataclasses.replace(auth, used_at=now, used_by_customer_id=customer.id)
                try:
                    self._repo.record_stamp(used, stamp)  # one write: code used + stamp
                except CodeAlreadyUsedError:
                    return StampResult.fail(Reason.CODIGO_USADO)
            return self._stamp_ok(customer, rule, stamp, now)

    def _stamp_ok(
        self, customer: Customer, rule: LoyaltyRule, stamp: Stamp, now: datetime
    ) -> StampResult:
        progress = self._progress(customer, rule, now)
        if rule.is_stamp_value:
            pps = rule.points_per_stamp
            receipt = (
                f"Sumaste {stamp.points} puntos ({format_stamps(stamp.points, pps)}). "
                f"Llevas {format_stamps(progress.points, pps)} ({progress.points} de "
                f"{rule.stamps_required} puntos). {RECEIPT_DISCLAIMER}"
            )
        elif rule.is_points:
            receipt = (
                f"Sumaste {stamp.points} puntos. Llevas {progress.points} puntos. "
                f"{RECEIPT_DISCLAIMER}"
            )
        else:
            receipt = (
                f"Sello registrado: {progress.valid_stamps}/{progress.stamps_required}. "
                f"{RECEIPT_DISCLAIMER}"
            )
        return StampResult(ok=True, stamp=stamp, progress=progress, receipt=receipt)

    # ---------------------------------------------------------------- progress & redemption
    def _consumed_ids(self, customer_id: str) -> set[str]:
        return {sid for r in self._repo.list_redemptions(customer_id) for sid in r.stamp_id_list}

    def points_balance(self, customer: Customer, rule: LoyaltyRule, now: datetime) -> PointsBalance:
        return points_balance_of(
            self._repo.list_stamps(customer.id),
            self._repo.list_redemptions(customer.id),
            rule,
            now,
        )

    def _progress(self, customer: Customer, rule: LoyaltyRule, now: datetime) -> Progress:
        if rule.is_points:
            bal = self.points_balance(customer, rule, now)
            first = rule.stamps_required  # cost of the cheapest reward
            return Progress(
                customer=customer,
                rule=rule,
                valid_stamps=bal.balance,
                stamps_required=first,
                remaining=max(first - bal.balance, 0),
                reward_available=bal.balance >= first,
                rewards_available=bal.balance // first,
                next_expiry=bal.next_expiry,
                tiers=tier_progress(bal.balance, rule.tier_list),
            )
        valid = valid_stamps(
            self._repo.list_stamps(customer.id), rule, now, self._consumed_ids(customer.id)
        )
        count = len(valid)
        return Progress(
            customer=customer,
            rule=rule,
            valid_stamps=count,
            stamps_required=rule.stamps_required,
            remaining=max(rule.stamps_required - count, 0),
            reward_available=count >= rule.stamps_required,
            rewards_available=count // rule.stamps_required,
            next_expiry=expires_at(valid[0], rule) if valid else None,
        )

    def get_progress(self, phone: str) -> Progress:
        rule = self.get_active_rule()
        if rule is None:
            raise ValueError(MESSAGES[Reason.SIN_REGLA])
        phone_e164 = normalize_phone(phone)
        customer = self._repo.get_customer_by_phone(phone_e164)
        if customer is None:
            raise CustomerNotFoundError(phone_e164)
        return self._progress(customer, rule, self._clock())

    def redeem_reward(
        self, phone: str, staff_pin: str, staff_label: str = "", *, tier: int | None = None
    ) -> RedemptionResult:
        """Deliver the reward. Points rules need ``tier``: the index of the chosen reward."""
        if not self._check_staff_pin(staff_pin):
            return RedemptionResult.fail(Reason.PIN_INVALIDO)
        rule = self.get_active_rule()
        if rule is None:
            return RedemptionResult.fail(Reason.SIN_REGLA)
        try:
            phone_e164 = normalize_phone(phone)
        except InvalidPhoneError:
            return RedemptionResult.fail(Reason.TELEFONO_INVALIDO)
        with self._lock:
            customer = self._repo.get_customer_by_phone(phone_e164)
            if customer is None:
                return RedemptionResult.fail(Reason.CLIENTE_NO_REGISTRADO)
            now = self._clock()
            if rule.is_points:
                return self._redeem_points(customer, rule, now, tier, staff_label)
            valid = valid_stamps(
                self._repo.list_stamps(customer.id), rule, now, self._consumed_ids(customer.id)
            )
            if len(valid) < rule.stamps_required:
                return RedemptionResult.fail(Reason.SIN_PREMIO)
            consumed = valid[: rule.stamps_required]  # FIFO: oldest first
            redemption = Redemption(
                id=new_id("red"),
                customer_id=customer.id,
                rule_id=rule.id,
                created_at=now,
                stamps_consumed=len(consumed),
                stamp_ids=";".join(s.id for s in consumed),
                staff_label=clean_text(staff_label, max_len=40),
            )
            try:
                self._repo.add_redemption(redemption)
            except RewardAlreadyDeliveredError:
                return RedemptionResult.fail(Reason.SIN_PREMIO)
            return self._redeem_ok(customer, rule, redemption, now)

    def _redeem_points(
        self,
        customer: Customer,
        rule: LoyaltyRule,
        now: datetime,
        tier: int | None,
        staff_label: str,
    ) -> RedemptionResult:
        tiers = rule.tier_list
        if tier is None or isinstance(tier, bool) or not 0 <= tier < len(tiers):
            return RedemptionResult.fail(Reason.PREMIO_INVALIDO)
        chosen = tiers[tier]
        if self.points_balance(customer, rule, now).balance < chosen.points:
            return RedemptionResult.fail(
                Reason.SIN_PREMIO, f"Aún no tiene los {chosen.points} puntos de ese premio."
            )
        redemption = Redemption(
            id=new_id("red"),
            customer_id=customer.id,
            rule_id=rule.id,
            created_at=now,
            stamps_consumed=0,
            stamp_ids="",
            staff_label=clean_text(staff_label, max_len=40),
            points_consumed=chosen.points,
            reward_label=chosen.reward,
        )
        self._repo.add_redemption(redemption)
        return self._redeem_ok(customer, rule, redemption, now)

    def _redeem_ok(
        self, customer: Customer, rule: LoyaltyRule, redemption: Redemption, now: datetime
    ) -> RedemptionResult:
        progress = self._progress(customer, rule, now)
        if not rule.is_points:
            receipt = f"Premio entregado: {rule.reward_description}. {RECEIPT_DISCLAIMER}"
            return RedemptionResult(
                ok=True, redemption=redemption, progress=progress, receipt=receipt
            )
        left = f"{progress.points} puntos"
        if rule.is_stamp_value:
            left += f" ({format_stamps(progress.points, rule.points_per_stamp)})"
        receipt = (
            f"Premio entregado: {redemption.reward_label} ({redemption.points_consumed} puntos). "
            f"Le quedan {left}. {RECEIPT_DISCLAIMER}"
        )
        return RedemptionResult(ok=True, redemption=redemption, progress=progress, receipt=receipt)


def _minimum_message(rule: LoyaltyRule) -> str:
    if rule.is_stamp_value:
        return f"La compra debe ser de {format_cop(rule.stamp_value_cop or 0)} o más para sumar sellos."
    if rule.is_points:
        floor = max(rule.min_purchase_cop or 0, rule.cop_per_point or 0)
        return f"La compra debe ser de {format_cop(floor)} o más para sumar puntos."
    return f"La compra debe ser de {format_cop(rule.min_purchase_cop or 0)} o más."
