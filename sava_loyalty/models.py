"""Domain entities. Frozen dataclasses with validation and row (de)serialization."""

from __future__ import annotations

import dataclasses
import types
import typing
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Self

from .clock import ensure_aware, from_iso, to_iso
from .phone import normalize_phone
from .points import MAX_COP_PER_POINT, Tier, format_tiers, parse_tiers
from .sanitize import clean_text, is_http_url
from .stamp_value import MAX_REWARD_STAMPS, MAX_STAMPS_PER_PURCHASE, points_per_stamp

RuleType = Literal["visit", "purchase", "points"]
RULE_TYPES: tuple[str, ...] = ("visit", "purchase", "points")
HEX_COLOR_LEN = 7
# Looks of the program besides the standard one (""). Each has its own stylesheet and card.
STYLE_BOTTLE = "frasco"  # perfume shops: the card is a bottle that fills up with every stamp
STYLES: tuple[str, ...] = ("", STYLE_BOTTLE)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# --------------------------------------------------------------------------- row mapping
def _convert(value: Any, hint: Any) -> Any:  # noqa: PLR0911 - one branch per supported type
    origin = typing.get_origin(hint)
    if origin in (typing.Union, types.UnionType):
        args = [a for a in typing.get_args(hint) if a is not type(None)]
        if value is None or value == "":
            return None
        return _convert(value, args[0])
    if hint is bool:
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "si", "sí", "verdadero"}
        return bool(value)
    if hint is int:
        if value is None or value == "":
            return 0
        return int(float(value)) if isinstance(value, str) and "." in value else int(value)
    if hint is datetime:
        return value if isinstance(value, datetime) else from_iso(str(value))
    if hint is str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
    return value  # Literal[...] and other pass-through types


class RowMixin:
    """Generic ``to_row`` / ``from_row`` based on dataclass fields and type hints."""

    def to_row(self) -> dict[str, Any]:
        row: dict[str, Any] = {}
        for f in dataclasses.fields(self):  # type: ignore[arg-type]
            value = getattr(self, f.name)
            row[f.name] = to_iso(value) if isinstance(value, datetime) else value
        return row

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Self:
        hints = typing.get_type_hints(cls)
        kwargs = {
            f.name: _convert(row.get(f.name), hints[f.name])
            for f in dataclasses.fields(cls)  # type: ignore[arg-type]
            if f.name in row
        }
        return cls(**kwargs)


def _check_int(name: str, value: object, low: int, high: int | None = None) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} debe ser un entero.")
    if value < low or (high is not None and value > high):
        raise ValueError(f"{name} fuera de rango.")


# --------------------------------------------------------------------------- entities
@dataclass(frozen=True)
class Business(RowMixin):
    id: str
    name: str
    logo_path: str = ""
    primary_color: str = "#1D4ED8"
    whatsapp: str = ""
    payment_url: str = ""
    active_rule_id: str = ""
    data_policy_url: str = ""
    code_ttl_minutes: int = 10
    style: str = ""

    def __post_init__(self) -> None:
        if self.style not in STYLES:  # an unknown look never breaks the page: standard one
            object.__setattr__(self, "style", "")
        name = clean_text(self.name, max_len=60)
        if not name:
            raise ValueError("El nombre del negocio es obligatorio.")
        object.__setattr__(self, "name", name)
        color = self.primary_color.strip()
        if len(color) != HEX_COLOR_LEN or color[0] != "#":
            raise ValueError("El color debe tener formato #RRGGBB.")
        try:
            int(color[1:], 16)
        except ValueError as exc:
            raise ValueError("El color debe tener formato #RRGGBB.") from exc
        object.__setattr__(self, "primary_color", color.upper())
        if self.whatsapp:
            object.__setattr__(self, "whatsapp", normalize_phone(self.whatsapp))
        for label, url in (
            ("payment_url", self.payment_url),
            ("data_policy_url", self.data_policy_url),
        ):
            if url and not is_http_url(url):
                raise ValueError(f"{label} debe ser una URL http(s) válida.")
        _check_int("code_ttl_minutes", self.code_ttl_minutes, 1, 120)


@dataclass(frozen=True)
class LoyaltyRule(RowMixin):
    id: str
    business_id: str
    version: int
    created_at: datetime
    rule_type: str
    stamps_required: int
    reward_description: str
    min_purchase_cop: int | None = None
    min_hours_between_stamps: int = 20
    stamp_expiry_days: int | None = None
    carry_over: bool = True
    # Points rules only: COP per point (1 point per ``cop_per_point`` pesos) and the reward tiers,
    # stored as text "50|Café gratis;120|Almuerzo". For them ``stamps_required`` and
    # ``reward_description`` mirror the cheapest tier so older screens keep making sense.
    cop_per_point: int | None = None
    tiers: str = ""
    # Stamps worth the purchase value (a points rule with one reward): pesos one stamp is worth
    # (also the minimum purchase) and an optional cap of stamps per purchase. ``None`` elsewhere.
    stamp_value_cop: int | None = None
    max_stamps_per_purchase: int | None = None

    def __post_init__(self) -> None:
        ensure_aware(self.created_at)
        if self.rule_type not in RULE_TYPES:
            raise ValueError("rule_type debe ser 'visit', 'purchase' o 'points'.")
        _check_int("min_hours_between_stamps", self.min_hours_between_stamps, 0, 24 * 90)
        if self.stamp_expiry_days is not None:
            _check_int("stamp_expiry_days", self.stamp_expiry_days, 1, 3650)
        if self.rule_type == "points":
            self._init_points()
            return
        if self.cop_per_point is not None or self.tiers:
            raise ValueError("Los puntos y las escalas solo aplican a reglas de puntos.")
        if self.stamp_value_cop is not None or self.max_stamps_per_purchase is not None:
            raise ValueError("El valor del sello solo aplica a sellos según el valor de la compra.")
        _check_int("stamps_required", self.stamps_required, 1, 50)
        if self.rule_type == "purchase":
            if self.min_purchase_cop is None:
                raise ValueError("min_purchase_cop es obligatorio para reglas de compra.")
            _check_int("min_purchase_cop", self.min_purchase_cop, 1)
        elif self.min_purchase_cop is not None:
            raise ValueError("min_purchase_cop solo aplica a reglas de compra.")
        reward = clean_text(self.reward_description, max_len=80)
        if not reward:
            raise ValueError("Describe el premio.")
        object.__setattr__(self, "reward_description", reward)

    def _init_points(self) -> None:
        if self.cop_per_point is None:
            raise ValueError("Indica cuántos pesos de compra dan un punto.")
        _check_int("cop_per_point", self.cop_per_point, 1, MAX_COP_PER_POINT)
        if self.min_purchase_cop is not None:
            _check_int("min_purchase_cop", self.min_purchase_cop, 1)
        tiers = parse_tiers(self.tiers)
        object.__setattr__(self, "tiers", format_tiers(tiers))
        object.__setattr__(self, "stamps_required", tiers[0].points)
        object.__setattr__(self, "reward_description", tiers[0].reward)
        if self.stamp_value_cop is None:
            if self.max_stamps_per_purchase is not None:
                raise ValueError("El máximo de sellos por compra solo aplica a sellos por valor.")
            return
        pps = points_per_stamp(self.stamp_value_cop, self.cop_per_point)
        if len(tiers) != 1:
            raise ValueError("Los sellos según el valor de la compra tienen un solo premio.")
        if tiers[0].points % pps or not 1 <= tiers[0].points // pps <= MAX_REWARD_STAMPS:
            raise ValueError(f"El premio debe costar de 1 a {MAX_REWARD_STAMPS} sellos enteros.")
        if self.max_stamps_per_purchase is not None:
            _check_int(
                "max_stamps_per_purchase", self.max_stamps_per_purchase, 1, MAX_STAMPS_PER_PURCHASE
            )
        # One stamp is also the minimum purchase.
        object.__setattr__(self, "min_purchase_cop", self.stamp_value_cop)

    @property
    def is_points(self) -> bool:
        return self.rule_type == "points"

    @property
    def is_stamp_value(self) -> bool:
        """Points rule shown as stamps: each stamp is worth ``stamp_value_cop`` pesos."""
        return self.is_points and self.stamp_value_cop is not None

    @property
    def points_per_stamp(self) -> int:
        """Points one stamp is worth (0 unless :attr:`is_stamp_value`)."""
        if not self.is_stamp_value:
            return 0
        return points_per_stamp(self.stamp_value_cop or 0, self.cop_per_point or 0)

    @property
    def reward_stamps(self) -> int:
        """Stamps the reward needs (0 unless :attr:`is_stamp_value`)."""
        pps = self.points_per_stamp
        return self.stamps_required // pps if pps else 0

    @property
    def needs_amount(self) -> bool:
        """Purchase and points rules need the purchase amount typed by staff."""
        return self.rule_type in ("purchase", "points")

    @property
    def tier_list(self) -> tuple[Tier, ...]:
        return parse_tiers(self.tiers) if self.is_points else ()


@dataclass(frozen=True)
class Customer(RowMixin):
    id: str
    name: str
    phone_e164: str
    created_at: datetime
    data_consent: bool
    consent_at: datetime | None = None

    def __post_init__(self) -> None:
        ensure_aware(self.created_at)
        name = clean_text(self.name, max_len=80)
        if not name:
            raise ValueError("El nombre es obligatorio.")
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "phone_e164", normalize_phone(self.phone_e164))
        if self.data_consent and self.consent_at is None:
            raise ValueError("consent_at es obligatorio cuando hay consentimiento.")

    @property
    def first_name(self) -> str:
        return self.name.split(" ")[0]


@dataclass(frozen=True)
class Stamp(RowMixin):
    id: str
    customer_id: str
    rule_id: str
    created_at: datetime
    auth_code_id: str
    amount_cop: int | None = None
    staff_label: str = ""
    points: int = 0  # points earned by this purchase (points rules only)


@dataclass(frozen=True)
class AuthCode(RowMixin):
    id: str
    code_hash: str
    created_at: datetime
    expires_at: datetime
    staff_label: str = ""
    used_at: datetime | None = None
    used_by_customer_id: str = ""
    # Purchase amount typed by staff when the code was generated (customers never type it).
    amount_cop: int | None = None


@dataclass(frozen=True)
class Redemption(RowMixin):
    id: str
    customer_id: str
    rule_id: str
    created_at: datetime
    stamps_consumed: int
    stamp_ids: str
    staff_label: str = ""
    points_consumed: int = 0  # points rules: points spent on this reward
    reward_label: str = ""  # points rules: which reward was delivered

    @property
    def stamp_id_list(self) -> list[str]:
        return [s for s in self.stamp_ids.split(";") if s]
