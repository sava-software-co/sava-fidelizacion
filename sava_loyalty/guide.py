"""What the customer screen offers at a glance: quick actions and a short "how it works" guide.

Pure logic (no Streamlit). Every URL is checked to be http(s) and every text is plain: the UI
escapes it when it builds the HTML.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

from .models import Business, LoyaltyRule
from .money import format_cop
from .sanitize import is_http_url


@dataclass(frozen=True)
class QuickAction:
    key: str
    title: str
    detail: str
    url: str


def quick_actions(business: Business) -> list[QuickAction]:
    """Shortcuts that this business has configured (payment link and WhatsApp), in that order."""
    actions: list[QuickAction] = []
    if business.payment_url and is_http_url(business.payment_url):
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


TOPICS = ("Cómo sumo", "Mis premios", "Mis datos")


def how_it_works(rule: LoyaltyRule | None, business_name: str) -> dict[str, list[str]]:
    """Three short answers the customer can tap through, written for this program's rule."""
    if rule is None:
        earn = ["El negocio está preparando su programa. Vuelve pronto."]
        prizes = ["Pronto verás aquí los premios."]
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
        unit = "puntos" if rule.is_points else "sellos"
        prizes.append(f"Tus {unit} duran {rule.stamp_expiry_days} días.")
    data = [
        "Solo guardamos tu nombre y tu celular, para llevar tu tarjeta.",
        f"Puedes pedirle a {business_name} que corrija o borre tus datos cuando quieras.",
        "No necesitas descargar ninguna app.",
    ]
    return dict(zip(TOPICS, (earn, prizes, data), strict=True))
