"""Google Wallet loyalty pass builder: LoyaltyClass/LoyaltyObject JSON and the signed save link.

Pure logic, no Streamlit. The UI reads the ``[google_wallet]`` section of ``st.secrets`` and passes
it to :meth:`WalletConfig.from_mapping`; while that section is missing the feature stays hidden.

Field names follow the official reference and the ``google-wallet/rest-samples`` Python example:

* https://developers.google.com/wallet/retail/loyalty-cards/rest/v1/loyaltyclass
* https://developers.google.com/wallet/retail/loyalty-cards/rest/v1/loyaltyobject
* https://developers.google.com/pay-wallet/products/wallet/reference/rest/v1/Jwt

Privacy (data minimization): the pass carries the customer's first name and an opaque id only.
The phone number never goes into the pass; :func:`build_loyalty_object` refuses to build one that
contains it.

Size: Google's FAQ warns about an 1800-character browser limit for the save link. A link that also
carries the class is longer, so once the class exists (created by the first save, or ahead of time
through the API) pass ``loyalty_class=None`` to :func:`save_url` to keep the link small.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import jwt

from .colors import safe_color
from .sanitize import clean_text, is_http_url
from .stamp_value import format_amount, stamp_hundredths, status_line

if TYPE_CHECKING:  # pragma: no cover - typing only
    from .models import Business
    from .services import Progress

SAVE_URL_PREFIX = "https://pay.google.com/gp/v/save/"
# Google's loyalty FAQ: "My JWT link URL exceeds the 1800 character limit browser restriction".
SAVE_URL_MAX_LEN = 1800
LANGUAGE = "es-CO"
COUNTRY = "CO"
SECRETS_SECTION = "google_wallet"
# Recommended maximum lengths from the reference pages (the app truncates longer text).
MAX_ACCOUNT_NAME = 20
MAX_ACCOUNT_ID = 20

_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]")
_SEPARATORS = re.compile(r"[\s().\-]")
_PEM_HEADER = "-----BEGIN PRIVATE KEY-----"
_PEM_HEADER_RSA = "-----BEGIN RSA PRIVATE KEY-----"
_REQUIRED_KEYS = ("issuer_id", "service_account_email", "private_key")


# --------------------------------------------------------------------------- configuration
@dataclass(frozen=True)
class WalletConfig:
    """Issuer account + service account used to sign the save link. Never logged or shown."""

    issuer_id: str
    service_account_email: str
    private_key_pem: str = field(repr=False)
    origins: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.issuer_id.isdigit():
            raise ValueError("El issuer_id de Google Wallet debe tener solo números.")
        email = self.service_account_email.strip()
        if "@" not in email or not email.endswith(".gserviceaccount.com"):
            raise ValueError(
                "service_account_email debe ser el correo de la cuenta de servicio "
                "(termina en .gserviceaccount.com)."
            )
        object.__setattr__(self, "service_account_email", email)
        key = self.private_key_pem.strip()
        if not key.startswith((_PEM_HEADER, _PEM_HEADER_RSA)):
            raise ValueError("private_key debe ser la clave privada PEM del archivo JSON.")
        object.__setattr__(self, "private_key_pem", key + "\n")
        for origin in self.origins:
            parts = urlsplit(origin)
            if parts.scheme != "https" or not parts.netloc or parts.path not in ("", "/"):
                raise ValueError("Cada origen debe ser solo https://dominio (sin rutas).")

    @classmethod
    def from_mapping(cls, m: Mapping[str, Any] | None) -> WalletConfig | None:
        """Build from the ``[google_wallet]`` secrets section; ``None`` while it is incomplete.

        Accepts the private key with real line breaks or with ``\\n`` escapes (as in the JSON key
        file), and ``origins`` as a list or a comma-separated string. Raises ``ValueError`` when
        every key is present but one is malformed, so the owner sees what to fix.
        """
        if m is None:
            return None
        values = {}
        for key in (*_REQUIRED_KEYS, "origins"):
            try:
                values[key] = m.get(key)
            except Exception:  # noqa: BLE001 - secrets objects may raise on odd keys
                values[key] = None
        if any(not isinstance(values[k], str) or not values[k].strip() for k in _REQUIRED_KEYS):
            return None
        raw_origins = values["origins"] or ()
        if isinstance(raw_origins, str):
            raw_origins = raw_origins.split(",")
        origins = tuple(o.strip().rstrip("/") for o in raw_origins if str(o).strip())
        return cls(
            issuer_id=str(values["issuer_id"]).strip(),
            service_account_email=str(values["service_account_email"]),
            private_key_pem=str(values["private_key"]).replace("\\n", "\n"),
            origins=origins,
        )


# --------------------------------------------------------------------------- ids and helpers
def safe_id(value: str) -> str:
    """Keep only the characters Google allows in ids (letters, digits, ``.``, ``_``, ``-``)."""
    cleaned = _SAFE_ID.sub("_", (value or "").strip())
    if not cleaned.strip("._-"):
        raise ValueError("Identificador vacío para Google Wallet.")
    return cleaned


def class_id(config: WalletConfig, business_id: str) -> str:
    return f"{config.issuer_id}.{safe_id(business_id)}"


def object_id(config: WalletConfig, business_id: str, customer_id: str) -> str:
    return f"{config.issuer_id}.{safe_id(business_id)}-{safe_id(customer_id)}"


def _localized(value: str) -> dict[str, Any]:
    return {"defaultValue": {"language": LANGUAGE, "value": value}}


def _require_https(url: str, label: str) -> str:
    url = (url or "").strip()
    if not is_http_url(url) or urlsplit(url).scheme != "https":
        raise ValueError(f"{label} debe ser una dirección https pública.")
    return url


def _phone_variants(phone_e164: str) -> tuple[str, ...]:
    digits = phone_e164.lstrip("+")
    return (digits, digits[2:]) if digits.startswith("57") else (digits,)


def contains_phone(payload: object, phone_e164: str) -> bool:
    """True when any form of the phone number (with or without +57) appears in ``payload``."""
    if not phone_e164:
        return False
    text = json.dumps(payload, ensure_ascii=False)
    compact = _SEPARATORS.sub("", text)  # catches "300 123 4567" and "300-123-4567"
    return any(variant in compact for variant in _phone_variants(phone_e164))


# --------------------------------------------------------------------------- class and object
def build_loyalty_class(config: WalletConfig, business: Business, logo_url: str) -> dict[str, Any]:
    """The business template (one per business). ``programLogo`` is required by Google.

    ``logo_url`` must be a public https image: Google downloads it, so the local ``logo_path`` of
    the business is not enough.
    """
    logo = _require_https(logo_url, "El logo del negocio")
    return {
        "id": class_id(config, business.id),
        "issuerName": business.name,
        "programName": business.name,
        "reviewStatus": "UNDER_REVIEW",
        "hexBackgroundColor": safe_color(business.primary_color).lower(),
        "countryCode": COUNTRY,
        "programLogo": {
            "sourceUri": {"uri": logo},
            "contentDescription": _localized(f"Logo de {business.name}"),
        },
    }


def _next_reward_text(progress: Progress) -> str:
    """One friendly line about the next reward ("Te faltan X para …")."""
    rule = progress.rule
    if rule.is_stamp_value:
        return status_line(rule, progress.points)
    if rule.is_points:
        pending = [t for t in progress.tiers if not t.ready]
        ready = [t for t in progress.tiers if t.ready]
        if pending:
            nxt = pending[0]
            unit = "punto" if nxt.missing == 1 else "puntos"
            return f"Te faltan {nxt.missing} {unit} para {nxt.tier.reward}."
        if ready:
            return f"¡Ya puedes canjear {ready[-1].tier.reward}! Pídelo en el mostrador."
        return f"Acumula puntos para {rule.reward_description}."
    if progress.reward_available:
        return f"¡Ya tienes {rule.reward_description}! Pídelo en el mostrador."
    unit = "sello" if progress.remaining == 1 else "sellos"
    return f"Te faltan {progress.remaining} {unit} para {rule.reward_description}."


def _balance(progress: Progress) -> dict[str, Any]:
    rule = progress.rule
    if rule.is_stamp_value:
        have = format_amount(stamp_hundredths(progress.points, rule.points_per_stamp))
        return {"label": "Sellos", "balance": {"string": f"{have}/{rule.reward_stamps}"}}
    if progress.rule.is_points:
        return {"label": "Puntos", "balance": {"int": int(progress.points)}}
    return {
        "label": "Sellos",
        "balance": {"string": f"{progress.filled}/{progress.stamps_required}"},
    }


def build_loyalty_object(
    config: WalletConfig, business: Business, progress: Progress, card_url: str
) -> dict[str, Any]:
    """One customer's card: first name, opaque id, balance, next reward and a QR to their page.

    ``card_url`` is the customer's own card page (https, no secrets). Raises ``ValueError`` if the
    phone number would end up anywhere in the pass.
    """
    customer = progress.customer
    url = _require_https(card_url, "El enlace de la tarjeta")
    first_name = clean_text(customer.first_name, max_len=MAX_ACCOUNT_NAME)
    obj: dict[str, Any] = {
        "id": object_id(config, business.id, customer.id),
        "classId": class_id(config, business.id),
        "state": "ACTIVE",
        "accountName": first_name,
        "accountId": safe_id(customer.id)[:MAX_ACCOUNT_ID],
        "loyaltyPoints": _balance(progress),
        "textModulesData": [
            {
                "id": "next_reward",
                "header": "Tu próximo premio",
                "body": _next_reward_text(progress),
            }
        ],
        "barcode": {"type": "QR_CODE", "value": url},
        "linksModuleData": {
            "uris": [
                {
                    "id": "card_page",
                    "uri": url,
                    "description": "Ver mi tarjeta",
                    "localizedDescription": _localized("Ver mi tarjeta"),
                }
            ]
        },
    }
    if progress.rewards_available and not progress.rule.is_points:
        obj["secondaryLoyaltyPoints"] = {
            "label": "Premios",
            "balance": {"int": int(progress.rewards_available)},
        }
    if contains_phone(obj, customer.phone_e164):
        raise ValueError("El pase de Google Wallet no puede llevar el celular del cliente.")
    return obj


# --------------------------------------------------------------------------- signed link
def jwt_claims(
    config: WalletConfig,
    loyalty_class: Mapping[str, Any] | None,
    loyalty_object: Mapping[str, Any],
    now_epoch: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"loyaltyObjects": [dict(loyalty_object)]}
    if loyalty_class is not None:
        payload["loyaltyClasses"] = [dict(loyalty_class)]
    return {
        "iss": config.service_account_email,
        "aud": "google",
        "typ": "savetowallet",
        "iat": int(now_epoch),
        "origins": list(config.origins),
        "payload": payload,
    }


def save_url(
    config: WalletConfig,
    loyalty_class: Mapping[str, Any] | None,
    loyalty_object: Mapping[str, Any],
    now_epoch: int,
) -> str:
    """``https://pay.google.com/gp/v/save/<jwt>`` signed RS256 with the service-account key.

    Including the class makes the first save create it; pass ``None`` once it exists to keep the
    link under :data:`SAVE_URL_MAX_LEN`.
    """
    claims = jwt_claims(config, loyalty_class, loyalty_object, now_epoch)
    token = jwt.encode(claims, config.private_key_pem, algorithm="RS256")
    return SAVE_URL_PREFIX + token


def fits_all_browsers(url: str) -> bool:
    """True when the save link is under the 1800-character limit Google's FAQ mentions."""
    return len(url) <= SAVE_URL_MAX_LEN


# --------------------------------------------------------------------------- setup status
SETUP_GUIDE = "docs/GOOGLE_WALLET.md"
SETUP_STEPS = (
    (
        "Crea la cuenta de emisor",
        "En Google Pay & Wallet Console, con la cuenta de Google de SAVA. Copia el Issuer ID.",
    ),
    (
        "Crea la cuenta de servicio",
        "En Google Cloud: activa la Google Wallet API, crea la cuenta de servicio y descarga su "
        "llave JSON. Guárdala solo en tu computador.",
    ),
    (
        "Dale permiso en Wallet",
        "En la consola de Wallet, en Users, invita el correo de la cuenta de servicio como "
        "Developer.",
    ),
    (
        "Pega los datos en Secrets",
        "En Streamlit: Settings, Secrets, agrega la sección [google_wallet] y pulsa Reboot app.",
    ),
)
_FIELD_LABELS = {
    "issuer_id": "issuer_id (número de la cuenta de emisor)",
    "service_account_email": "service_account_email (correo de la cuenta de servicio)",
    "private_key": "private_key (llave del archivo JSON)",
    "card_base_url": "card_base_url (dirección https de la app)",
    "logo_url": "logo_url (logo público https)",
}


@dataclass(frozen=True)
class WalletStatus:
    """Whether the «Guardar en Google Wallet» button shows, and what is missing (never values)."""

    active: bool
    summary: str
    missing: tuple[str, ...] = ()


def _text(m: Mapping[str, Any], key: str) -> str:
    try:
        value = m.get(key)
    except Exception:  # noqa: BLE001 - secrets objects may raise on odd keys
        return ""
    return value.strip() if isinstance(value, str) else ""


def pass_logo_url(section: Mapping[str, Any] | None, slug: str) -> str:
    """Public https logo for the pass: per business (``logos.<enlace>``) or the default one."""
    m = section or {}
    try:
        logos = dict(m.get("logos") or {})
    except Exception:  # noqa: BLE001 - a malformed logos table counts as empty
        logos = {}
    url = str(logos.get(slug) or _text(m, "logo_url") or "").strip()
    return url if urlsplit(url).scheme == "https" and is_http_url(url) else ""


def setup_status(section: Mapping[str, Any] | None, slug: str = "principal") -> WalletStatus:
    """Read the ``[google_wallet]`` secrets section and say, in plain words, if it is ready.

    Only field *names* are reported; secret values are never copied into the answer.
    """
    m = section or {}
    missing = [k for k in (*_REQUIRED_KEYS, "card_base_url") if not _text(m, k)]
    if not pass_logo_url(m, slug) and not _text(m, "logo_url"):
        missing.append("logo_url")
    if missing:
        names = tuple(_FIELD_LABELS[k] for k in missing)
        summary = (
            "Inactivo: todavía no está configurado. Tus clientes con Android no ven el botón."
            if len(missing) >= len(_FIELD_LABELS)
            else "Inactivo: faltan datos en Secrets."
        )
        return WalletStatus(False, summary, names)
    try:
        WalletConfig.from_mapping(m)
    except ValueError as exc:
        return WalletStatus(False, f"Inactivo: {exc}")
    base = _text(m, "card_base_url")
    if urlsplit(base).scheme != "https" or not is_http_url(base):
        return WalletStatus(False, "Inactivo: card_base_url debe empezar por https://.")
    if not pass_logo_url(m, slug):
        return WalletStatus(False, "Inactivo: el logo debe ser una dirección https pública.")
    return WalletStatus(
        True,
        "Activo: tus clientes con Android ven «Guardar en Google Wallet» bajo su tarjeta.",
    )
