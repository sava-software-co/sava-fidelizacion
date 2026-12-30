"""What the customer screen offers at a glance: tiles, the three steps, prizes and questions.

Pure logic (no Streamlit). Every URL is checked to be http(s) and every text is plain: the UI
escapes it when it builds the HTML.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from urllib.parse import quote

from .models import STYLE_BOTTLE, Business, LoyaltyRule
from .money import format_cop
from .sanitize import is_payment_url
from .stamp_value import earn_line, format_stamps, missing_hint, points_line, status_line

if TYPE_CHECKING:  # services imports a lot; the guide only reads a Progress it is handed
    from .services import Progress


@dataclass(frozen=True)
class QuickAction:
    key: str
    title: str
    detail: str
    url: str


def quick_actions(business: Business) -> list[QuickAction]:
    """Shortcuts that this business has configured (payment link and WhatsApp), in that order."""
    actions: list[QuickAction] = []
    if is_payment_url(business.payment_url):
        actions.append(QuickAction("pagar", "Pagar", "Con Bre-B en segundos", business.payment_url))
    if business.whatsapp:
        text = quote(f"Hola {business.name}, tengo una pregunta sobre mi tarjeta.", safe="")
        actions.append(
            QuickAction(
                "whatsapp",
                "Escríbenos",
                "Por WhatsApp",
                f"https://wa.me/{business.whatsapp.lstrip('+')}?text={text}",
            )
        )
    return actions


def eyebrow(business: Business) -> str:
    """Short line over the business name on the customer screen."""
    return "Llena Tu Frasco" if business.style == STYLE_BOTTLE else "Programa de fidelidad"


def bottle_line(rule: LoyaltyRule | None) -> str:
    """What the bottle means, before the customer opens the card (empty: this rule has no stamps)."""
    if rule is None or (rule.is_points and not rule.is_stamp_value):
        return ""
    total = rule.reward_stamps if rule.is_stamp_value else rule.stamps_required
    return f"Cada sello llena tu frasco. Con {_stamps_word(total)}, reclamas tu premio."


TOPICS = ("Cómo sumo", "Mis premios", "Mis datos")


def how_it_works(rule: LoyaltyRule | None, business_name: str) -> dict[str, list[str]]:
    """Three short answers the customer can tap through, written for this program's rule."""
    if rule is None:
        earn = ["El negocio está preparando su programa. Vuelve pronto."]
        prizes = ["Pronto verás aquí los premios."]
    elif rule.is_stamp_value:
        earn = [
            earn_line(rule),
            f"Por dentro son puntos: {points_line(rule)}. Lo que sobra queda para la próxima.",
            "Al pagar, pide tu código de 6 dígitos y escríbelo en tu tarjeta.",
        ]
        if rule.max_stamps_per_purchase:
            earn.append(f"Máximo {_stamps_word(rule.max_stamps_per_purchase)} por compra.")
        prizes = [
            f"Con {_stamps_word(rule.reward_stamps)} ({rule.stamps_required} puntos) ganas: "
            f"{rule.reward_description}."
        ]
    elif rule.is_points:
        earn = [
            f"Cada {format_cop(rule.cop_per_point or 0)} de compra suma 1 punto.",
            "Al pagar, pide tu código de 6 dígitos y escríbelo en tu tarjeta.",
            "Tus puntos aparecen al instante.",
        ]
        if rule.min_purchase_cop:
            earn.append(f"Compra mínima para sumar: {format_cop(rule.min_purchase_cop)}.")
        prizes = [f"{t.points} puntos: {t.reward}." for t in rule.tier_list]
        prizes.append("Elige: un premio pronto o junta más para uno mejor.")
    else:
        if rule.rule_type == "purchase" and rule.min_purchase_cop:
            first = f"Cada compra de {format_cop(rule.min_purchase_cop)} o más suma un sello."
        else:
            first = "Cada visita suma un sello."
        earn = [first, "Pide tu código en el mostrador y escríbelo en tu tarjeta."]
        prizes = [f"Con {rule.stamps_required} sellos ganas: {rule.reward_description}."]
    if rule is not None and rule.stamp_expiry_days:
        unit = "puntos" if rule.is_points and not rule.is_stamp_value else "sellos"
        prizes.append(f"Tus {unit} duran {rule.stamp_expiry_days} días.")
    data = [
        "Solo guardamos tu nombre y tu celular, para llevar tu tarjeta.",
        f"Puedes pedirle a {business_name} que corrija o borre tus datos cuando quieras.",
        "No necesitas descargar ninguna app.",
    ]
    return dict(zip(TOPICS, (earn, prizes, data), strict=True))


# --------------------------------------------------------------------------- customer portal
# In-page shortcuts: fixed anchors only (never built from business or customer text).
CARD_ANCHOR = "mi-tarjeta"
PRIZES_ANCHOR = "mis-premios"
STEPS_ANCHOR = "como-sumo"
FAQ_ANCHOR = "preguntas"
ANCHORS = (CARD_ANCHOR, PRIZES_ANCHOR, STEPS_ANCHOR, FAQ_ANCHOR)


MAX_TILES = 5  # one compact row of icon buttons on a ~390 px phone


def portal_tiles(business: Business) -> list[QuickAction]:
    """The compact row of icon buttons on top of the customer screen (3 to 5 of them).

    "Tarjeta" (with the prizes right under it), "Cómo sumo" and "Preguntas" jump within the page;
    "Pagar" and "Escríbenos" appear only when the business set its payment link or WhatsApp.
    """
    outside = {a.key: a for a in quick_actions(business)}
    order = [
        QuickAction("tarjeta", "Tarjeta", "Tus sellos y premios", f"#{CARD_ANCHOR}"),
        outside.get("pagar"),
        outside.get("whatsapp"),
        QuickAction("como", "Cómo sumo", "Tres pasos y listo", f"#{STEPS_ANCHOR}"),
        QuickAction("preguntas", "Preguntas", "Dudas rápidas", f"#{FAQ_ANCHOR}"),
    ]
    return [t for t in order if t is not None][:MAX_TILES]


def promise(rule: LoyaltyRule | None) -> str:
    """One line under the business name: what the customer gets ("" when there is no rule)."""
    if rule is None:
        return ""
    if rule.is_stamp_value:
        return f"Junta {_stamps_word(rule.reward_stamps)} y gana: {rule.reward_description}"
    if rule.is_points:
        return f"Suma puntos con cada compra y canjéalos desde {rule.stamps_required} puntos"
    return f"Junta {rule.stamps_required} sellos y gana: {rule.reward_description}"


@dataclass(frozen=True)
class Step:
    title: str
    detail: str


def earn_steps(rule: LoyaltyRule | None) -> tuple[Step, Step, Step]:
    """ "Cómo sumo" in three steps, written for the active rule."""
    code = Step("Escribe tu código", "Te lo dan al pagar. Va aquí, en tu tarjeta.")
    if rule is None:
        return (
            Step("Compra", "Muy pronto podrás sumar."),
            code,
            Step("Gana tu premio", "El negocio está preparando su premio."),
        )
    if rule.is_stamp_value:
        return (
            Step("Compra", earn_line(rule)),
            code,
            Step(
                "Gana tu premio",
                f"Con {_stamps_word(rule.reward_stamps)}: {rule.reward_description}.",
            ),
        )
    if rule.is_points:
        return (
            Step("Compra", f"Cada {format_cop(rule.cop_per_point or 0)} suma 1 punto."),
            code,
            Step("Canjea tu premio", f"Desde {rule.stamps_required} puntos."),
        )
    if rule.rule_type == "purchase" and rule.min_purchase_cop:
        first = Step("Compra", f"Desde {format_cop(rule.min_purchase_cop)} suma 1 sello.")
    else:
        first = Step("Visítanos", "Cada visita suma 1 sello.")
    return (
        first,
        code,
        Step("Gana tu premio", f"Con {rule.stamps_required} sellos: {rule.reward_description}."),
    )


def steps_done(progress: Progress | None) -> int:
    """How many of the three steps the customer already did (0 until the card is open)."""
    if progress is None or progress.valid_stamps <= 0:
        return 0
    return 3 if progress.reward_available else 2


@dataclass(frozen=True)
class Nudge:
    """The next-reward message shown big above the card."""

    headline: str
    detail: str
    percent: int
    ready: bool


def next_reward(progress: Progress) -> Nudge:
    """What the customer is closest to, in one big line plus a short detail."""
    if progress.is_stamp_value:
        return _stamp_value_nudge(progress)
    if progress.is_points:
        pending = next((t for t in progress.tiers if not t.ready), None)
        if pending is None:
            return Nudge("¡Te alcanza para cualquier premio!", "Pídelo en el mostrador.", 100, True)
        n = pending.missing
        headline = "¡Solo te falta 1 punto!" if n == 1 else f"Te faltan {n} puntos"
        unit = "punto" if progress.points == 1 else "puntos"
        detail = f"Para {pending.tier.reward}. Tienes {progress.points} {unit}."
        return Nudge(headline, detail, pending.percent, False)
    reward = progress.rule.reward_description
    if progress.reward_available:
        return Nudge("¡Tu premio está listo!", f"{reward}. Pídelo en el mostrador.", 100, True)
    n = progress.remaining
    headline = "¡Solo te falta 1 sello!" if n == 1 else f"Te faltan {n} sellos"
    detail = f"Para {reward}. Llevas {progress.valid_stamps} de {progress.stamps_required}."
    percent = round(progress.filled * 100 / max(progress.stamps_required, 1))
    return Nudge(headline, detail, percent, False)


def _stamps_word(n: int) -> str:
    return f"{n} {'sello' if n == 1 else 'sellos'}"


def _stamp_value_nudge(progress: Progress) -> Nudge:
    rule = progress.rule
    pps = rule.points_per_stamp
    detail = status_line(rule, progress.points)
    if progress.reward_available:
        return Nudge("¡Tu premio está listo!", f"{rule.reward_description}. {detail}", 100, True)
    missing = progress.remaining
    headline = f"Te faltan {format_stamps(missing, pps)}"
    percent = min(100, progress.points * 100 // max(rule.stamps_required, 1))
    return Nudge(headline, f"Para {rule.reward_description}. {detail}", percent, False)


def stamp_value_card_note(progress: Progress) -> str:
    """The line under the stamp-value card (same text as the nudge detail)."""
    return status_line(progress.rule, progress.points)


@dataclass(frozen=True)
class Prize:
    title: str
    cost: str
    status: str = ""  # "" until the customer opens the card
    percent: int | None = None
    ready: bool = False


def prizes(rule: LoyaltyRule | None, progress: Progress | None = None) -> list[Prize]:
    """Every prize of the program; with the open card, how far the customer is from each."""
    if rule is None:
        return []
    if rule.is_stamp_value:
        cost = f"{_stamps_word(rule.reward_stamps)} · {rule.stamps_required} puntos"
        if progress is None:
            return [Prize(rule.reward_description, cost)]
        missing = progress.remaining
        status = (
            "¡Listo para pedir!"
            if progress.reward_available
            else f"Te faltan {missing} puntos ({missing_hint(rule, missing)})"
        )
        pct = min(100, progress.points * 100 // max(rule.stamps_required, 1))
        return [Prize(rule.reward_description, cost, status, pct, progress.reward_available)]
    if rule.is_points:
        if progress is None or not progress.tiers:
            return [Prize(t.reward, f"{t.points} puntos") for t in rule.tier_list]
        return [
            Prize(
                t.tier.reward,
                f"{t.tier.points} puntos",
                "¡Listo para canjear!" if t.ready else f"Te faltan {t.missing}",
                t.percent,
                t.ready,
            )
            for t in progress.tiers
        ]
    cost = f"{rule.stamps_required} sellos"
    if progress is None:
        return [Prize(rule.reward_description, cost)]
    pct = round(progress.filled * 100 / max(progress.stamps_required, 1))
    status = (
        "¡Listo para pedir!" if progress.reward_available else f"Te faltan {progress.remaining}"
    )
    return [Prize(rule.reward_description, cost, status, pct, progress.reward_available)]


def _bigger_purchase(rule: LoyaltyRule) -> str:
    text = f"Una compra mayor suma la parte que corresponde: {points_line(rule)}."
    text += " Nada se pierde: lo que sobra cuenta para tu próxima compra."
    if rule.max_stamps_per_purchase:
        text += f" Cada compra suma máximo {_stamps_word(rule.max_stamps_per_purchase)}."
    return text


MAX_FAQ = 3
MIN_FAQ = 2


def _expiry_text(rule: LoyaltyRule) -> str:
    days = rule.stamp_expiry_days
    if not days:
        return ""
    if rule.is_stamp_value:
        return f"Lo que sumas en cada compra dura {days} días; lo más antiguo se usa primero."
    if rule.is_points:
        return f"Cada punto dura {days} días; los más antiguos se usan primero."
    return f"Cada sello dura {days} días desde que lo sumas."


def faq(rule: LoyaltyRule | None, business: Business) -> list[tuple[str, str]]:
    """The 2 or 3 questions customers ask most, written for this program.

    1. ¿Cómo sumo? (with how long the code lasts), 2. ¿Cómo reclamo mi premio? (with expiry, only
    once there is a rule) and 3. ¿Qué datos guardan? (with how to delete them, Ley 1581).
    Questions are fixed text (they become expander labels); answers are plain text.
    """
    minutes = int(business.code_ttl_minutes)
    if rule is None:
        earn = "El negocio está preparando su programa. Vuelve pronto."
    elif rule.is_stamp_value:
        earn = f"{earn_line(rule)} {_bigger_purchase(rule)}"
    else:
        earn = " ".join(how_it_works(rule, business.name)["Cómo sumo"])
    earn += (
        f" Pide tu código de 6 dígitos al pagar: dura {minutes} "
        f"{'minuto' if minutes == 1 else 'minutos'} y sirve una sola vez."
    )
    items = [("¿Cómo sumo?", earn)]
    if rule is not None:
        if rule.is_stamp_value:
            redeem = (
                f"Cuando completes {_stamps_word(rule.reward_stamps)} "
                f"({rule.stamps_required} puntos), dilo en el mostrador: te entregan "
                f"{rule.reward_description} y se descuentan esos puntos. Lo que sobre sigue "
                "contando para el próximo."
            )
        elif rule.is_points:
            redeem = (
                "En el mostrador eliges un premio que te alcance y se descuentan esos puntos. "
                "Puedes canjear uno pronto o juntar para uno mejor."
            )
        else:
            redeem = (
                f"Cuando completes {rule.stamps_required} sellos, dilo en el mostrador: "
                f"te entregan {rule.reward_description} y tu tarjeta vuelve a empezar."
            )
        expiry = _expiry_text(rule)
        items.append(("¿Cómo reclamo mi premio?", f"{redeem} {expiry}".strip()))
    items.append(
        (
            "¿Qué datos guardan?",
            "Solo tu nombre y tu celular, para llevar tu tarjeta. "
            f"Pídele a {business.name} que los corrija o los borre cuando quieras "
            "(Ley 1581 de 2012). No necesitas descargar ninguna app.",
        )
    )
    return items[:MAX_FAQ]
