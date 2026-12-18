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
from .sanitize import clean_text, is_http_url

RuleType = Literal["visit", "purchase"]
RULE_TYPES: tuple[str, ...] = ("visit", "purchase")
HEX_COLOR_LEN = 7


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
    primary_color: str = "#2563EB"
    whatsapp: str = ""
    payment_url: str = ""
    active_rule_id: str = ""
    data_policy_url: str = ""
    code_ttl_minutes: int = 10

    def __post_init__(self) -> None:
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

    def __post_init__(self) -> None:
        ensure_aware(self.created_at)
        if self.rule_type not in RULE_TYPES:
            raise ValueError("rule_type debe ser 'visit' o 'purchase'.")
        _check_int("stamps_required", self.stamps_required, 1, 50)
        _check_int("min_hours_between_stamps", self.min_hours_between_stamps, 0, 24 * 90)
        if self.stamp_expiry_days is not None:
            _check_int("stamp_expiry_days", self.stamp_expiry_days, 1, 3650)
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

    @property
    def stamp_id_list(self) -> list[str]:
        return [s for s in self.stamp_ids.split(";") if s]
