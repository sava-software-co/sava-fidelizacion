"""Stamps worth the purchase value (pure logic, no Streamlit).

The business keeps its stamp card ("3 sellos = chip gratis", one stamp per $40.000) but a bigger
purchase is worth more than one stamp: $70.000 is 1,75 stamps. Underneath it is a points rule
(1 point per ``cop_per_point`` pesos) with one reward, so balances, expiry (oldest points first)
and redemptions reuse ``points.replay_balance``. A stamp is ``stamp_value_cop // cop_per_point``
points, and the reward costs ``stamps × points_per_stamp`` points. Leftover points always carry to
the next purchase, so no peso is lost.

Money stays integer COP. Stamps are shown with two decimals, rounded down, so the screen never
promises more than the customer has.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from .money import format_cop
from .points import MAX_COP_PER_POINT, format_tiers, make_tiers, points_for

MAX_STAMP_VALUE_COP = 100_000_000
MAX_REWARD_STAMPS = 50
MAX_STAMPS_PER_PURCHASE = 50
DEFAULT_COP_PER_POINT = 1_000
PREVIEW_AMOUNTS = (40_000, 70_000, 100_000, 120_000)


class StampValueRule(Protocol):
    """What these helpers read from a ``LoyaltyRule`` (kept as a protocol to avoid a cycle)."""

    cop_per_point: int | None
    stamp_value_cop: int | None
    max_stamps_per_purchase: int | None
    stamps_required: int  # reward cost in points (mirrors the single tier)
    reward_description: str


# --------------------------------------------------------------------------- arithmetic
def points_per_stamp(stamp_value_cop: int, cop_per_point: int) -> int:
    """Points one stamp is worth. The stamp value must be a whole number of points.

    Requiring an exact division (40.000 / 1.000 = 40) keeps every screen honest: no rounding
    decides whether a purchase reached a stamp.
    """
    for name, value, high in (
        ("El valor del sello", stamp_value_cop, MAX_STAMP_VALUE_COP),
        ("Los pesos por punto", cop_per_point, MAX_COP_PER_POINT),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= high:
            raise ValueError(f"{name} debe ser un número entero entre 1 y {format_cop(high)}.")
    if cop_per_point > stamp_value_cop:
        raise ValueError("Los pesos por punto no pueden ser más que el valor de un sello.")
    if stamp_value_cop % cop_per_point:
        raise ValueError(
            "El valor del sello debe ser múltiplo de los pesos por punto "
            f"(por ejemplo {format_cop(40_000)} y {format_cop(1_000)})."
        )
    return stamp_value_cop // cop_per_point


def purchase_points(
    amount_cop: int | None,
    *,
    cop_per_point: int,
    stamp_value_cop: int,
    max_stamps: int | None = None,
) -> int:
    """Points a purchase earns: nothing below one stamp, capped at ``max_stamps`` stamps."""
    if amount_cop is None or amount_cop < stamp_value_cop:
        return 0
    earned = points_for(amount_cop, cop_per_point)
    if max_stamps is not None:
        earned = min(earned, max_stamps * points_per_stamp(stamp_value_cop, cop_per_point))
    return earned


def stamp_hundredths(points: int, pps: int) -> int:
    """Stamps × 100, rounded down (70 points at 40 per stamp -> 175)."""
    if pps <= 0 or points <= 0:
        return 0
    return points * 100 // pps


def format_amount(hundredths: int) -> str:
    """175 -> "1,75"; 200 -> "2"; 150 -> "1,5" (Colombian decimal comma)."""
    whole, cents = divmod(max(hundredths, 0), 100)
    if cents == 0:
        return str(whole)
    return f"{whole},{cents:02d}".rstrip("0")


def format_stamps(points: int, pps: int) -> str:
    """ "1,75 sellos", "1 sello", "0 sellos"."""
    hundredths = stamp_hundredths(points, pps)
    return f"{format_amount(hundredths)} {'sello' if hundredths == 100 else 'sellos'}"


def purchases_hint(
    missing: int,
    *,
    cop_per_point: int,
    stamp_value_cop: int,
    max_stamps: int | None = None,
) -> str:
    """How the customer can earn ``missing`` points: "2 compras de $40.000 o 1 de $50.000"."""
    if missing <= 0:
        return ""
    pps = points_per_stamp(stamp_value_cop, cop_per_point)
    count = -(-missing // pps)  # ceil
    if count == 1:
        return f"1 compra de {format_cop(stamp_value_cop)}"
    hint = f"{count} compras de {format_cop(stamp_value_cop)}"
    if max_stamps is None or missing <= max_stamps * pps:
        hint += f" o 1 de {format_cop(missing * cop_per_point)}"
    return hint


# --------------------------------------------------------------------------- rule fields
def rule_fields(
    *,
    stamp_value_cop: int,
    stamps_for_reward: int,
    reward: str,
    cop_per_point: int = DEFAULT_COP_PER_POINT,
    max_stamps_per_purchase: int | None = None,
) -> dict[str, object]:
    """The ``LoyaltyRule`` fields of a stamp-value rule (a points rule with one reward)."""
    pps = points_per_stamp(stamp_value_cop, cop_per_point)
    if (
        isinstance(stamps_for_reward, bool)
        or not isinstance(stamps_for_reward, int)
        or not 1 <= stamps_for_reward <= MAX_REWARD_STAMPS
    ):
        raise ValueError(f"Los sellos para el premio deben ser de 1 a {MAX_REWARD_STAMPS}.")
    tiers = make_tiers([(stamps_for_reward * pps, reward)])
    return {
        "rule_type": "points",
        "stamps_required": tiers[0].points,
        "reward_description": tiers[0].reward,
        "min_purchase_cop": stamp_value_cop,
        "cop_per_point": cop_per_point,
        "tiers": format_tiers(tiers),
        "stamp_value_cop": stamp_value_cop,
        "max_stamps_per_purchase": max_stamps_per_purchase,
    }


# --------------------------------------------------------------------------- admin preview
@dataclass(frozen=True)
class PreviewRow:
    amount_cop: int
    points: int
    stamps: str  # "1,75 sellos"


@dataclass(frozen=True)
class Preview:
    rows: tuple[PreviewRow, ...]
    points_per_stamp: int
    reward_points: int
    reward_spend_cop: int  # purchases needed for the reward, in pesos

    @property
    def summary(self) -> str:
        return f"El premio sale con {format_cop(self.reward_spend_cop)} en compras."


def preview(
    *,
    stamp_value_cop: int,
    stamps_for_reward: int,
    cop_per_point: int = DEFAULT_COP_PER_POINT,
    max_stamps: int | None = None,
    amounts: Iterable[int] = PREVIEW_AMOUNTS,
) -> Preview:
    """What a few purchase values give, for the live table in Administración."""
    pps = points_per_stamp(stamp_value_cop, cop_per_point)
    rows = []
    for amount in amounts:
        pts = purchase_points(
            amount,
            cop_per_point=cop_per_point,
            stamp_value_cop=stamp_value_cop,
            max_stamps=max_stamps,
        )
        rows.append(PreviewRow(amount, pts, format_stamps(pts, pps)))
    reward_points = stamps_for_reward * pps
    return Preview(tuple(rows), pps, reward_points, reward_points * cop_per_point)


# --------------------------------------------------------------------------- screen texts
def _pps(rule: StampValueRule) -> int:
    return points_per_stamp(rule.stamp_value_cop or 0, rule.cop_per_point or 0)


def missing_hint(rule: StampValueRule, missing: int) -> str:
    return purchases_hint(
        missing,
        cop_per_point=rule.cop_per_point or 0,
        stamp_value_cop=rule.stamp_value_cop or 0,
        max_stamps=rule.max_stamps_per_purchase,
    )


def status_line(rule: StampValueRule, points: int) -> str:
    """«1,75 sellos · 70 de 120 puntos · te faltan 50 puntos (2 compras de $40.000 o 1 de $50.000)»."""
    cost = rule.stamps_required
    stamps = format_stamps(points, _pps(rule))
    if points >= cost:
        return f"{stamps} · {points} puntos · ¡tu premio está listo!"
    missing = cost - points
    unit = "punto" if missing == 1 else "puntos"
    return (
        f"{stamps} · {points} de {cost} puntos · te faltan {missing} {unit} "
        f"({missing_hint(rule, missing)})"
    )


def earn_line(rule: StampValueRule) -> str:
    """ "Cada compra de $40.000 suma 1 sello; $70.000 suman 1,75 sellos."."""
    value = rule.stamp_value_cop or 0
    text = f"Cada compra de {format_cop(value)} suma 1 sello"
    if rule.max_stamps_per_purchase == 1:
        return text + "."
    cpp = rule.cop_per_point or 0
    example = value * 7 // 4 // cpp * cpp
    pts = purchase_points(
        example,
        cop_per_point=cpp,
        stamp_value_cop=value,
        max_stamps=rule.max_stamps_per_purchase,
    )
    return f"{text}; {format_cop(example)} suman {format_stamps(pts, _pps(rule))}."


def points_line(rule: StampValueRule) -> str:
    """ "1 punto por cada $1.000 · 40 puntos = 1 sello"."""
    return f"1 punto por cada {format_cop(rule.cop_per_point or 0)} · {_pps(rule)} puntos = 1 sello"


def purchase_text(rule: StampValueRule, amount_cop: int | None) -> str:
    """What one purchase gives, shown at the counter before the code is created."""
    if amount_cop is None:
        return ""
    value = rule.stamp_value_cop or 0
    if amount_cop < value:
        return f"Con {format_cop(amount_cop)} no suma: el mínimo es {format_cop(value)} (1 sello)."
    pts = purchase_points(
        amount_cop,
        cop_per_point=rule.cop_per_point or 0,
        stamp_value_cop=value,
        max_stamps=rule.max_stamps_per_purchase,
    )
    text = f"Esta compra suma {pts} puntos = {format_stamps(pts, _pps(rule))}"
    if points_for(amount_cop, rule.cop_per_point or 0) > pts:
        text += f" (máximo {rule.max_stamps_per_purchase} por compra)"
    return text + "."
