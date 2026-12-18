"""Customer insights: per-customer progress and one-by-one WhatsApp reminder candidates.

Nothing here sends a message. The functions only build the text and a ``wa.me`` link so the
business owner can open the chat and send it themselves from their own WhatsApp.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum
from urllib.parse import quote

from .clock import bogota_date
from .models import Customer, LoyaltyRule, Redemption, Stamp
from .phone import normalize_phone
from .rules import expires_at, valid_stamps
from .sanitize import clean_text

DEFAULT_EXPIRY_WINDOW_DAYS = 7
_MESSAGE_MAX_LEN = 500


class ReminderKind(StrEnum):
    ONE_AWAY = "a_un_sello"
    REWARD_READY = "premio_listo"
    EXPIRING = "sellos_por_vencer"


REMINDER_TITLES: dict[ReminderKind, str] = {
    ReminderKind.REWARD_READY: "Premio listo sin canjear",
    ReminderKind.EXPIRING: "Sellos por vencer",
    ReminderKind.ONE_AWAY: "A un sello del premio",
}


@dataclass(frozen=True)
class CustomerStatus:
    """Valid (unconsumed, unexpired) stamps of one customer under the active rule."""

    customer: Customer
    valid: tuple[Stamp, ...]
    stamps_required: int

    @property
    def count(self) -> int:
        return len(self.valid)

    @property
    def reward_available(self) -> bool:
        return self.count >= self.stamps_required

    @property
    def rewards_available(self) -> int:
        return self.count // self.stamps_required


@dataclass(frozen=True)
class Reminder:
    customer: Customer
    kind: ReminderKind
    reason: str
    message: str
    link: str


@dataclass(frozen=True)
class ReminderGroups:
    reward_ready: tuple[Reminder, ...] = ()
    expiring: tuple[Reminder, ...] = ()
    one_away: tuple[Reminder, ...] = ()

    def group(self, kind: ReminderKind) -> tuple[Reminder, ...]:
        return {
            ReminderKind.REWARD_READY: self.reward_ready,
            ReminderKind.EXPIRING: self.expiring,
            ReminderKind.ONE_AWAY: self.one_away,
        }[kind]

    @property
    def total(self) -> int:
        return len(self.reward_ready) + len(self.expiring) + len(self.one_away)


# --------------------------------------------------------------------------- building blocks
def customer_statuses(
    customers: Iterable[Customer],
    stamps: Iterable[Stamp],
    redemptions: Iterable[Redemption],
    rule: LoyaltyRule,
    now: datetime,
) -> list[CustomerStatus]:
    """Progress of every customer, using the same validity rules as the counter."""
    by_customer: dict[str, list[Stamp]] = defaultdict(list)
    for stamp in stamps:
        by_customer[stamp.customer_id].append(stamp)
    consumed: dict[str, set[str]] = defaultdict(set)
    for redemption in redemptions:
        consumed[redemption.customer_id].update(redemption.stamp_id_list)
    return [
        CustomerStatus(
            customer=c,
            valid=tuple(valid_stamps(by_customer.get(c.id, []), rule, now, consumed[c.id])),
            stamps_required=rule.stamps_required,
        )
        for c in customers
    ]


def reward_ready_ids(statuses: Iterable[CustomerStatus]) -> set[str]:
    """Ids of customers who have a reward available right now."""
    return {s.customer.id for s in statuses if s.reward_available}


def expiring_stamps(
    valid: Iterable[Stamp],
    rule: LoyaltyRule,
    now: datetime,
    within_days: int = DEFAULT_EXPIRY_WINDOW_DAYS,
) -> list[Stamp]:
    """Valid stamps whose expiry falls on a Bogota day from today up to ``within_days`` ahead."""
    if within_days < 0:
        raise ValueError("within_days must be >= 0.")
    last_day = bogota_date(now) + timedelta(days=within_days)
    result = []
    for stamp in valid:
        limit = expires_at(stamp, rule)
        if limit is not None and now < limit and bogota_date(limit) <= last_day:
            result.append(stamp)
    return sorted(result, key=lambda s: (s.created_at, s.id))


def whatsapp_link(phone_e164: str, message: str) -> str:
    """``https://wa.me/<digits>?text=<message>`` (opens the chat; nothing is sent)."""
    digits = normalize_phone(phone_e164).lstrip("+")
    return f"https://wa.me/{digits}?text={quote(message, safe='')}"


def _fmt_date(value: date) -> str:
    return f"{value:%d/%m/%Y}"


def _stamps_word(n: int) -> str:
    return "sello" if n == 1 else "sellos"


def _finish(text: str) -> str:
    return clean_text(text, max_len=_MESSAGE_MAX_LEN)


# --------------------------------------------------------------------------- messages
def one_away_message(first_name: str, reward: str, business_name: str) -> str:
    return _finish(
        f"Hola {first_name}, te falta 1 sello para tu {reward} en {business_name}. ¡Te esperamos!"
    )


def reward_ready_message(
    first_name: str, reward: str, business_name: str, expires_on: date | None = None
) -> str:
    tail = (
        f"Reclámalo antes del {_fmt_date(expires_on)}, cuando empiezan a vencer tus sellos."
        if expires_on
        else "Pásate a reclamarlo cuando quieras."
    )
    return _finish(
        f"Hola {first_name}, ¡ya tienes tu {reward} en {business_name}! {tail} ¡Te esperamos!"
    )


def expiring_message(
    first_name: str,
    business_name: str,
    reward: str,
    *,
    expiring: int,
    first_expiry: date,
    same_day: bool,
    have: int,
    required: int,
) -> str:
    verb = "vence" if expiring == 1 else "vencen"
    when = (
        f"el {_fmt_date(first_expiry)}" if same_day else f"a partir del {_fmt_date(first_expiry)}"
    )
    return _finish(
        f"Hola {first_name}, tienes {expiring} {_stamps_word(expiring)} en {business_name} "
        f"que {verb} {when}. Llevas {have} de {required} para tu {reward}. "
        "Ven antes y no los pierdas. ¡Te esperamos!"
    )


def comeback_message(
    first_name: str, business_name: str, *, have: int = 0, required: int = 0, reward: str = ""
) -> str:
    """Friendly "we miss you" text for customers at risk of not coming back."""
    progress = (
        f" Llevas {have} de {required} sellos para tu {reward}."
        if have > 0 and required > 0 and reward
        else ""
    )
    return _finish(
        f"Hola {first_name}, hace rato no te vemos en {business_name}.{progress} "
        "¡Te esperamos pronto!"
    )


# --------------------------------------------------------------------------- candidates
def _sort_key(reminder: Reminder) -> tuple[str, str]:
    return (reminder.customer.first_name.lower(), reminder.customer.id)


def reminder_candidates(
    customers: Iterable[Customer],
    stamps: Iterable[Stamp],
    redemptions: Iterable[Redemption],
    rule: LoyaltyRule,
    business_name: str,
    now: datetime,
    within_days: int = DEFAULT_EXPIRY_WINDOW_DAYS,
) -> ReminderGroups:
    """Customers worth a one-by-one WhatsApp reminder, in three groups.

    Only customers with ``data_consent`` are considered. Each customer appears in at most one
    group, by priority: reward ready > stamps about to expire > one stamp away.
    """
    consenting = [c for c in customers if c.data_consent]
    ready: list[Reminder] = []
    expiring: list[tuple[datetime, Reminder]] = []
    one_away: list[Reminder] = []
    reward = rule.reward_description
    for status in customer_statuses(consenting, stamps, redemptions, rule, now):
        customer = status.customer
        name = customer.first_name
        soon = expiring_stamps(status.valid, rule, now, within_days)
        first_limit = expires_at(soon[0], rule) if soon else None
        first_day = bogota_date(first_limit) if first_limit else None

        if status.reward_available:
            n = status.rewards_available
            reason = f"Tiene {n} {'premio' if n == 1 else 'premios'} sin canjear."
            if first_day:
                reason += f" Sus sellos empiezan a vencer el {_fmt_date(first_day)}."
            message = reward_ready_message(name, reward, business_name, first_day)
            ready.append(
                Reminder(
                    customer,
                    ReminderKind.REWARD_READY,
                    reason,
                    message,
                    whatsapp_link(customer.phone_e164, message),
                )
            )
        elif soon and first_limit and first_day:
            last_day = bogota_date(expires_at(soon[-1], rule) or first_limit)
            same_day = last_day == first_day
            reason = (
                f"{len(soon)} {_stamps_word(len(soon))} por vencer "
                f"({'el' if same_day else 'desde el'} {_fmt_date(first_day)}); "
                f"lleva {status.count} de {status.stamps_required}."
            )
            message = expiring_message(
                name,
                business_name,
                reward,
                expiring=len(soon),
                first_expiry=first_day,
                same_day=same_day,
                have=status.count,
                required=status.stamps_required,
            )
            reminder = Reminder(
                customer,
                ReminderKind.EXPIRING,
                reason,
                message,
                whatsapp_link(customer.phone_e164, message),
            )
            expiring.append((first_limit, reminder))
        elif status.count >= 1 and status.count == status.stamps_required - 1:
            reason = f"Lleva {status.count} de {status.stamps_required} sellos."
            message = one_away_message(name, reward, business_name)
            one_away.append(
                Reminder(
                    customer,
                    ReminderKind.ONE_AWAY,
                    reason,
                    message,
                    whatsapp_link(customer.phone_e164, message),
                )
            )
    return ReminderGroups(
        reward_ready=tuple(sorted(ready, key=_sort_key)),
        expiring=tuple(r for _, r in sorted(expiring, key=lambda p: (p[0], *_sort_key(p[1])))),
        one_away=tuple(sorted(one_away, key=_sort_key)),
    )
