"""One-to-one WhatsApp reminders (pure logic, no Streamlit).

The business opens each reminder in its own WhatsApp through a ``wa.me`` link with the text
already written and presses Send itself. Nothing here sends messages, and there is no bulk
sending: every reminder is a single chat with a single customer.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from urllib.parse import quote

from .clock import bogota_date
from .models import Customer, LoyaltyRule, Redemption, Stamp
from .phone import format_phone
from .points import almost_there, expiring_within
from .rules import expires_at, points_balance_of, valid_stamps
from .stamp_value import format_stamps, missing_hint, stamp_hundredths

DEFAULT_EXPIRY_WINDOW_DAYS = 7
_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


class ReminderKind(StrEnum):
    PREMIO_LISTO = "PREMIO_LISTO"
    SELLOS_POR_VENCER = "SELLOS_POR_VENCER"
    CASI_PREMIO = "CASI_PREMIO"


KIND_LABELS: dict[ReminderKind, str] = {
    ReminderKind.PREMIO_LISTO: "Premio listo",
    ReminderKind.SELLOS_POR_VENCER: "Sellos por vencer",
    ReminderKind.CASI_PREMIO: "A un sello",
}
# Same kinds, worded for a points program.
POINTS_KIND_LABELS: dict[ReminderKind, str] = {
    ReminderKind.PREMIO_LISTO: "Premio listo",
    ReminderKind.SELLOS_POR_VENCER: "Puntos por vencer",
    ReminderKind.CASI_PREMIO: "Cerca del premio",
}
# Lower number = shown first (most urgent for the customer).
_PRIORITY = {
    ReminderKind.PREMIO_LISTO: 0,
    ReminderKind.SELLOS_POR_VENCER: 1,
    ReminderKind.CASI_PREMIO: 2,
}


@dataclass(frozen=True)
class Reminder:
    customer_id: str
    name: str
    phone_e164: str
    kind: ReminderKind
    valid_stamps: int
    stamps_required: int
    expiring_stamps: int
    expiring_on: datetime | None
    message: str
    whatsapp_url: str
    is_points: bool = False  # valid_stamps = points balance, stamps_required = cheapest reward

    @property
    def label(self) -> str:
        return (POINTS_KIND_LABELS if self.is_points else KIND_LABELS)[self.kind]

    @property
    def unit(self) -> str:
        return "puntos" if self.is_points else "sellos"

    @property
    def phone_display(self) -> str:
        return format_phone(self.phone_e164)


def spanish_date(value: datetime) -> str:
    """``2026-12-24T...`` -> ``24 de diciembre`` (Bogota calendar day)."""
    day = bogota_date(value)
    return f"{day.day} de {_MONTHS[day.month - 1]}"


def whatsapp_link(phone_e164: str, text: str) -> str:
    """``wa.me`` link that opens a chat with ``phone_e164`` and the text already written."""
    return f"https://wa.me/{phone_e164.lstrip('+')}?text={quote(text, safe='')}"


def _next_action(rule: LoyaltyRule) -> str:
    return "tu próxima compra" if rule.needs_amount else "tu próxima visita"


def reminder_message(
    kind: ReminderKind,
    *,
    first_name: str,
    business_name: str,
    rule: LoyaltyRule,
    valid_count: int,
    expiring_count: int = 0,
    expiring_on: datetime | None = None,
) -> str:
    """The text the business sends. Short, friendly and specific to the customer."""
    hello = f"Hola {first_name}, te saludamos de {business_name}."
    reward = rule.reward_description
    if rule.is_points:
        return _points_message(kind, hello, rule, valid_count, expiring_count, expiring_on)
    if kind is ReminderKind.PREMIO_LISTO:
        return f"{hello} ¡Ya tienes tu premio: {reward}! Pásate cuando quieras a reclamarlo."
    if kind is ReminderKind.SELLOS_POR_VENCER:
        if expiring_on is None:
            raise ValueError("expiring_on is required for SELLOS_POR_VENCER.")
        stamps = "sello vence" if expiring_count == 1 else f"{expiring_count} sellos vencen"
        return (
            f"{hello} Tu {stamps} el {spanish_date(expiring_on)}. Llevas {valid_count} de "
            f"{rule.stamps_required} para {reward}. Ven antes de esa fecha para no perderlos."
        )
    return (
        f"{hello} Llevas {valid_count} de {rule.stamps_required} sellos: con "
        f"{_next_action(rule)} ganas {reward}. ¡Te esperamos!"
    )


def _points_message(
    kind: ReminderKind,
    hello: str,
    rule: LoyaltyRule,
    balance: int,
    expiring: int,
    expiring_on: datetime | None,
) -> str:
    if rule.is_stamp_value:
        return _stamp_value_message(kind, hello, rule, balance, expiring, expiring_on)
    tiers = rule.tier_list
    ready = [t for t in tiers if t.points <= balance]
    if kind is ReminderKind.PREMIO_LISTO:
        best = ready[-1].reward if ready else rule.reward_description
        return (
            f"{hello} Ya tienes {balance} puntos y te alcanzan para {best}. "
            "Pásate cuando quieras a reclamarlo."
        )
    if kind is ReminderKind.SELLOS_POR_VENCER:
        if expiring_on is None:
            raise ValueError("expiring_on is required for SELLOS_POR_VENCER.")
        return (
            f"{hello} {expiring} de tus puntos vencen el {spanish_date(expiring_on)}. "
            f"Llevas {balance} puntos. Ven antes de esa fecha para no perderlos."
        )
    nxt = next((t for t in tiers if t.points > balance), tiers[-1])
    return (
        f"{hello} Llevas {balance} puntos: te faltan {max(nxt.points - balance, 0)} para "
        f"{nxt.reward}. ¡Te esperamos!"
    )


def _stamp_value_message(
    kind: ReminderKind,
    hello: str,
    rule: LoyaltyRule,
    balance: int,
    expiring: int,
    expiring_on: datetime | None,
) -> str:
    pps = rule.points_per_stamp
    have = format_stamps(balance, pps)
    reward = rule.reward_description
    if kind is ReminderKind.PREMIO_LISTO:
        return f"{hello} Ya tienes {have}: ¡tu premio {reward} está listo! Pásate a reclamarlo."
    if kind is ReminderKind.SELLOS_POR_VENCER:
        if expiring_on is None:
            raise ValueError("expiring_on is required for SELLOS_POR_VENCER.")
        verb = "vence" if stamp_hundredths(expiring, pps) == 100 else "vencen"
        return (
            f"{hello} {format_stamps(expiring, pps)} de tu tarjeta {verb} el "
            f"{spanish_date(expiring_on)}. Llevas {have}. Ven antes de esa fecha para no perderlos."
        )
    missing = max(rule.stamps_required - balance, 0)
    return (
        f"{hello} Llevas {have}: con {missing_hint(rule, missing)} ganas {reward}. ¡Te esperamos!"
    )


def come_back_message(first_name: str, business_name: str, rule: LoyaltyRule | None) -> str:
    """Friendly "we miss you" text for a customer who stopped coming."""
    text = f"Hola {first_name}, te saludamos de {business_name}. ¡Hace rato no te vemos!"
    if rule is not None:
        text += f" Recuerda que con tus sellos ganas {rule.reward_description}."
    return f"{text} Te esperamos."


def build_reminders(
    customers: Iterable[Customer],
    stamps: Iterable[Stamp],
    redemptions: Iterable[Redemption],
    rule: LoyaltyRule,
    business_name: str,
    now: datetime,
    *,
    expiry_window_days: int = DEFAULT_EXPIRY_WINDOW_DAYS,
) -> list[Reminder]:
    """At most one reminder per customer who authorized data use, most urgent first.

    * ``PREMIO_LISTO``: has enough valid stamps for the reward.
    * ``SELLOS_POR_VENCER``: some valid stamp expires within ``expiry_window_days``.
    * ``CASI_PREMIO``: exactly one stamp away from the reward.
    """
    if expiry_window_days < 1:
        raise ValueError("expiry_window_days debe ser al menos 1.")
    stamps_by_customer: dict[str, list[Stamp]] = {}
    for s in stamps:
        stamps_by_customer.setdefault(s.customer_id, []).append(s)
    consumed: dict[str, set[str]] = {}
    for r in redemptions:
        consumed.setdefault(r.customer_id, set()).update(r.stamp_id_list)
    horizon = now + timedelta(days=expiry_window_days)
    if rule.is_points:
        return _sorted(
            _points_reminders(
                customers, stamps_by_customer, redemptions, rule, business_name, now, horizon
            ),
            now,
        )

    result: list[Reminder] = []
    for customer in customers:
        if not customer.data_consent:
            continue
        valid = valid_stamps(
            stamps_by_customer.get(customer.id, []),
            rule,
            now,
            consumed.get(customer.id, set()),
        )
        count = len(valid)
        if count == 0:
            continue
        expiring = [
            s for s in valid if (limit := expires_at(s, rule)) is not None and limit <= horizon
        ]
        expiring_on = min((expires_at(s, rule) for s in expiring), default=None)  # type: ignore[type-var]
        if count >= rule.stamps_required:
            kind = ReminderKind.PREMIO_LISTO
        elif expiring:
            kind = ReminderKind.SELLOS_POR_VENCER
        elif count == rule.stamps_required - 1:
            kind = ReminderKind.CASI_PREMIO
        else:
            continue
        message = reminder_message(
            kind,
            first_name=customer.first_name,
            business_name=business_name,
            rule=rule,
            valid_count=count,
            expiring_count=len(expiring),
            expiring_on=expiring_on,
        )
        result.append(
            Reminder(
                customer_id=customer.id,
                name=customer.name,
                phone_e164=customer.phone_e164,
                kind=kind,
                valid_stamps=count,
                stamps_required=rule.stamps_required,
                expiring_stamps=len(expiring),
                expiring_on=expiring_on,
                message=message,
                whatsapp_url=whatsapp_link(customer.phone_e164, message),
            )
        )
    return _sorted(result, now)


def _sorted(result: list[Reminder], now: datetime) -> list[Reminder]:
    far_future = now + timedelta(days=36500)
    return sorted(
        result,
        key=lambda r: (_PRIORITY[r.kind], r.expiring_on or far_future, r.name.lower()),
    )


def _points_reminders(
    customers: Iterable[Customer],
    stamps_by_customer: dict[str, list[Stamp]],
    redemptions: Iterable[Redemption],
    rule: LoyaltyRule,
    business_name: str,
    now: datetime,
    horizon: datetime,
) -> list[Reminder]:
    redemptions_by: dict[str, list[Redemption]] = {}
    for r in redemptions:
        redemptions_by.setdefault(r.customer_id, []).append(r)
    tiers = rule.tier_list
    result: list[Reminder] = []
    for customer in customers:
        if not customer.data_consent:
            continue
        bal = points_balance_of(
            stamps_by_customer.get(customer.id, []),
            redemptions_by.get(customer.id, []),
            rule,
            now,
        )
        if bal.balance <= 0:
            continue
        expiring, expiring_on = expiring_within(bal, horizon)
        if bal.balance >= rule.stamps_required:
            kind = ReminderKind.PREMIO_LISTO
        elif expiring:
            kind = ReminderKind.SELLOS_POR_VENCER
        elif almost_there(bal.balance, tiers):
            kind = ReminderKind.CASI_PREMIO
        else:
            continue
        message = reminder_message(
            kind,
            first_name=customer.first_name,
            business_name=business_name,
            rule=rule,
            valid_count=bal.balance,
            expiring_count=expiring,
            expiring_on=expiring_on,
        )
        result.append(
            Reminder(
                customer_id=customer.id,
                name=customer.name,
                phone_e164=customer.phone_e164,
                kind=kind,
                valid_stamps=bal.balance,
                stamps_required=rule.stamps_required,
                expiring_stamps=expiring,
                expiring_on=expiring_on,
                message=message,
                whatsapp_url=whatsapp_link(customer.phone_e164, message),
                is_points=True,
            )
        )
    return result
