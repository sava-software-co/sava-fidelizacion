from __future__ import annotations

import json
from datetime import UTC, datetime

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from sava_loyalty import wallet
from sava_loyalty.models import Business, Customer, LoyaltyRule
from sava_loyalty.points import tier_progress
from sava_loyalty.services import Progress

NOW = datetime(2026, 12, 26, 15, 0, tzinfo=UTC)
NOW_EPOCH = int(NOW.timestamp())
PHONE = "+573001234567"
EMAIL = "wallet-signer@sava-test.iam.gserviceaccount.com"
CARD_URL = "https://sava-fidelizacion.streamlit.app/?n=barberia"
LOGO_URL = "https://example.com/logo.png"


@pytest.fixture(scope="module")
def keys() -> tuple[str, bytes]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return private_pem, public_pem


@pytest.fixture
def config(keys: tuple[str, bytes]) -> wallet.WalletConfig:
    return wallet.WalletConfig(
        issuer_id="3388000000012345678",
        service_account_email=EMAIL,
        private_key_pem=keys[0],
        origins=("https://sava-fidelizacion.streamlit.app",),
    )


@pytest.fixture
def business() -> Business:
    return Business(id="biz bar/beria#1", name="Barbería El Corte", primary_color="#1d4ed8")


@pytest.fixture
def customer() -> Customer:
    return Customer(
        id="cus_abc123",
        name="Laura Gómez Pérez",
        phone_e164=PHONE,
        created_at=NOW,
        data_consent=True,
        consent_at=NOW,
    )


def stamps_progress(customer: Customer, filled: int, required: int = 8, rewards: int = 0):
    rule = LoyaltyRule(
        id="rule_1",
        business_id="biz",
        version=1,
        created_at=NOW,
        rule_type="visit",
        stamps_required=required,
        reward_description="Corte gratis",
    )
    return Progress(
        customer=customer,
        rule=rule,
        valid_stamps=filled,
        stamps_required=required,
        remaining=max(required - filled, 0),
        reward_available=rewards > 0,
        rewards_available=rewards,
        next_expiry=None,
    )


def points_progress(customer: Customer, balance: int, *, with_tiers: bool = True):
    rule = LoyaltyRule(
        id="rule_p",
        business_id="biz",
        version=1,
        created_at=NOW,
        rule_type="points",
        stamps_required=0,
        reward_description="",
        cop_per_point=1000,
        tiers="50|Café gratis;120|Almuerzo",
    )
    tiers = tier_progress(balance, rule.tier_list) if with_tiers else ()
    return Progress(
        customer=customer,
        rule=rule,
        valid_stamps=balance,
        stamps_required=rule.stamps_required,
        remaining=max(rule.stamps_required - balance, 0),
        reward_available=balance >= rule.stamps_required,
        rewards_available=0,
        next_expiry=None,
        tiers=tiers,
    )


# --------------------------------------------------------------------------- config
def test_from_mapping_none_when_incomplete(keys):
    assert wallet.WalletConfig.from_mapping(None) is None
    assert wallet.WalletConfig.from_mapping({}) is None
    assert wallet.WalletConfig.from_mapping({"issuer_id": "123", "private_key": keys[0]}) is None
    assert (
        wallet.WalletConfig.from_mapping(
            {"issuer_id": "123", "service_account_email": EMAIL, "private_key": "  "}
        )
        is None
    )


def test_from_mapping_survives_secrets_that_raise():
    class Exploding:
        def get(self, key):
            raise KeyError(key)

    assert wallet.WalletConfig.from_mapping(Exploding()) is None


def test_from_mapping_parses_escaped_key_and_origin_string(keys):
    escaped = keys[0].replace("\n", "\\n")
    cfg = wallet.WalletConfig.from_mapping(
        {
            "issuer_id": " 3388000000012345678 ",
            "service_account_email": EMAIL,
            "private_key": escaped,
            "origins": "https://a.streamlit.app/, https://b.example.com",
        }
    )
    assert cfg is not None
    assert cfg.issuer_id == "3388000000012345678"
    assert cfg.origins == ("https://a.streamlit.app", "https://b.example.com")
    assert "\\n" not in cfg.private_key_pem
    assert "PRIVATE KEY" not in repr(cfg)  # the key never shows in logs


def test_from_mapping_accepts_origin_list_and_no_origins(keys):
    base = {"issuer_id": "1", "service_account_email": EMAIL, "private_key": keys[0]}
    assert wallet.WalletConfig.from_mapping(base).origins == ()
    listed = wallet.WalletConfig.from_mapping({**base, "origins": ["https://x.com", ""]})
    assert listed.origins == ("https://x.com",)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("issuer_id", "33880-abc", "solo números"),
        ("service_account_email", "joseph@gmail.com", "gserviceaccount"),
        ("private_key", "not a key", "PEM"),
        ("origins", "http://insecure.com", "https"),
        ("origins", "https://x.com/path", "https"),
    ],
)
def test_from_mapping_rejects_malformed(keys, field, value, message):
    data = {"issuer_id": "123", "service_account_email": EMAIL, "private_key": keys[0]}
    data[field] = value
    with pytest.raises(ValueError, match=message):
        wallet.WalletConfig.from_mapping(data)


# --------------------------------------------------------------------------- ids
def test_ids_are_sanitized(config):
    assert wallet.safe_id("biz bar/beria#1") == "biz_bar_beria_1"
    assert wallet.class_id(config, "biz bar/beria#1") == "3388000000012345678.biz_bar_beria_1"
    assert wallet.object_id(config, "biz/1", "cus ñ 9") == "3388000000012345678.biz_1-cus___9"
    with pytest.raises(ValueError):
        wallet.safe_id("  ")
    with pytest.raises(ValueError):
        wallet.safe_id("..")


# --------------------------------------------------------------------------- class
def test_loyalty_class_fields(config, business):
    cls = wallet.build_loyalty_class(config, business, LOGO_URL)
    assert cls["id"] == "3388000000012345678.biz_bar_beria_1"
    assert cls["programName"] == cls["issuerName"] == "Barbería El Corte"
    assert cls["reviewStatus"] == "UNDER_REVIEW"
    assert cls["hexBackgroundColor"] == "#1d4ed8"
    assert cls["programLogo"]["sourceUri"]["uri"] == LOGO_URL
    assert cls["programLogo"]["contentDescription"]["defaultValue"]["language"] == "es-CO"
    assert cls["countryCode"] == "CO"


@pytest.mark.parametrize("logo", ["", "http://example.com/logo.png", "logo.png", "ftp://x/y"])
def test_loyalty_class_requires_public_https_logo(config, business, logo):
    with pytest.raises(ValueError, match="https"):
        wallet.build_loyalty_class(config, business, logo)


def test_legacy_color_maps_to_current_default(config):
    biz = Business(id="b", name="X", primary_color="#2563EB")
    assert wallet.build_loyalty_class(config, biz, LOGO_URL)["hexBackgroundColor"] == "#1d4ed8"


# --------------------------------------------------------------------------- object
def test_stamps_object(config, business, customer):
    obj = wallet.build_loyalty_object(config, business, stamps_progress(customer, 5), CARD_URL)
    assert obj["id"] == "3388000000012345678.biz_bar_beria_1-cus_abc123"
    assert obj["classId"] == "3388000000012345678.biz_bar_beria_1"
    assert obj["state"] == "ACTIVE"
    assert obj["accountName"] == "Laura"
    assert obj["accountId"] == "cus_abc123"
    assert obj["loyaltyPoints"] == {"label": "Sellos", "balance": {"string": "5/8"}}
    assert obj["textModulesData"][0]["body"] == "Te faltan 3 sellos para Corte gratis."
    assert obj["barcode"] == {"type": "QR_CODE", "value": CARD_URL}
    link = obj["linksModuleData"]["uris"][0]
    assert link["uri"] == CARD_URL
    assert link["localizedDescription"]["defaultValue"]["language"] == "es-CO"
    assert "secondaryLoyaltyPoints" not in obj


def test_stamps_object_one_left_and_reward_ready(config, business, customer):
    one = wallet.build_loyalty_object(config, business, stamps_progress(customer, 7), CARD_URL)
    assert one["textModulesData"][0]["body"] == "Te faltan 1 sello para Corte gratis."
    ready = wallet.build_loyalty_object(
        config, business, stamps_progress(customer, 8, rewards=2), CARD_URL
    )
    assert ready["loyaltyPoints"]["balance"] == {"string": "8/8"}
    assert ready["textModulesData"][0]["body"].startswith("¡Ya tienes Corte gratis!")
    assert ready["secondaryLoyaltyPoints"] == {"label": "Premios", "balance": {"int": 2}}


def test_points_object(config, business, customer):
    obj = wallet.build_loyalty_object(config, business, points_progress(customer, 30), CARD_URL)
    assert obj["loyaltyPoints"] == {"label": "Puntos", "balance": {"int": 30}}
    assert obj["textModulesData"][0]["body"] == "Te faltan 20 puntos para Café gratis."
    one = wallet.build_loyalty_object(config, business, points_progress(customer, 49), CARD_URL)
    assert one["textModulesData"][0]["body"] == "Te faltan 1 punto para Café gratis."
    mid = wallet.build_loyalty_object(config, business, points_progress(customer, 60), CARD_URL)
    assert mid["textModulesData"][0]["body"] == "Te faltan 60 puntos para Almuerzo."
    top = wallet.build_loyalty_object(config, business, points_progress(customer, 130), CARD_URL)
    assert top["textModulesData"][0]["body"].startswith("¡Ya puedes canjear Almuerzo!")
    assert "secondaryLoyaltyPoints" not in top


def test_points_object_without_tier_progress(config, business, customer):
    progress = points_progress(customer, 10, with_tiers=False)
    obj = wallet.build_loyalty_object(config, business, progress, CARD_URL)
    assert obj["textModulesData"][0]["body"] == "Acumula puntos para Café gratis."


def test_object_requires_https_card_url(config, business, customer):
    with pytest.raises(ValueError, match="https"):
        wallet.build_loyalty_object(
            config, business, stamps_progress(customer, 1), "http://insecure.example.com"
        )


@pytest.mark.parametrize(
    "card_url",
    [
        "https://x.example.com/?p=3001234567",
        "https://x.example.com/?p=573001234567",
        "https://x.example.com/?p=300-123-4567",
    ],
)
def test_object_refuses_phone_number(config, business, customer, card_url):
    with pytest.raises(ValueError, match="celular"):
        wallet.build_loyalty_object(config, business, stamps_progress(customer, 1), card_url)


def test_contains_phone_edge_cases():
    assert not wallet.contains_phone({"a": 1}, "")
    assert wallet.contains_phone({"a": "tel 3001234567"}, PHONE)
    assert not wallet.contains_phone({"a": "300123456"}, PHONE)
    assert wallet.contains_phone({"a": "1234567"}, "+1234567")  # non-57 numbers too


def test_long_names_are_trimmed(config, business, keys):
    long = Customer(
        id="cus_" + "x" * 40,
        name="Maximiliano-Alejandro-Fernando Ruiz",
        phone_e164=PHONE,
        created_at=NOW,
        data_consent=False,
    )
    obj = wallet.build_loyalty_object(config, business, stamps_progress(long, 1), CARD_URL)
    assert len(obj["accountName"]) <= wallet.MAX_ACCOUNT_NAME
    assert len(obj["accountId"]) <= wallet.MAX_ACCOUNT_ID


# --------------------------------------------------------------------------- JWT
def _decode(url: str, public_pem: bytes) -> dict:
    assert url.startswith(wallet.SAVE_URL_PREFIX)
    token = url.removeprefix(wallet.SAVE_URL_PREFIX)
    assert jwt.get_unverified_header(token)["alg"] == "RS256"
    return jwt.decode(token, public_pem, algorithms=["RS256"], audience="google")


@pytest.mark.parametrize("kind", ["stamps", "points"])
def test_save_url_signed_and_decodes(config, business, customer, keys, kind):
    progress = stamps_progress(customer, 3) if kind == "stamps" else points_progress(customer, 75)
    cls = wallet.build_loyalty_class(config, business, LOGO_URL)
    obj = wallet.build_loyalty_object(config, business, progress, CARD_URL)
    url = wallet.save_url(config, cls, obj, NOW_EPOCH)
    claims = _decode(url, keys[1])
    assert claims["iss"] == EMAIL
    assert claims["aud"] == "google"
    assert claims["typ"] == "savetowallet"
    assert claims["iat"] == NOW_EPOCH
    assert claims["origins"] == ["https://sava-fidelizacion.streamlit.app"]
    assert claims["payload"]["loyaltyClasses"] == [cls]
    assert claims["payload"]["loyaltyObjects"] == [obj]
    text = json.dumps(claims, ensure_ascii=False)
    for variant in ("3001234567", "573001234567", PHONE, "Gómez"):
        assert variant not in text  # data minimization: no phone, no surname


def test_save_url_without_class_is_short(config, business, customer, keys):
    obj = wallet.build_loyalty_object(config, business, stamps_progress(customer, 3), CARD_URL)
    url = wallet.save_url(config, None, obj, NOW_EPOCH)
    claims = _decode(url, keys[1])
    assert "loyaltyClasses" not in claims["payload"]
    assert wallet.fits_all_browsers(url)
    full = wallet.save_url(
        config, wallet.build_loyalty_class(config, business, LOGO_URL), obj, NOW_EPOCH
    )
    assert len(full) > len(url)
    assert not wallet.fits_all_browsers("x" * (wallet.SAVE_URL_MAX_LEN + 1))


def test_save_url_rejects_wrong_key(config, business, customer):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key()
    other_pem = other.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    obj = wallet.build_loyalty_object(config, business, stamps_progress(customer, 3), CARD_URL)
    url = wallet.save_url(config, None, obj, NOW_EPOCH)
    with pytest.raises(jwt.InvalidSignatureError):
        _decode(url, other_pem)


# --------------------------------------------------------------------------- setup status
def _section(keys, **extra):
    base = {
        "issuer_id": "3388000000012345678",
        "service_account_email": EMAIL,
        "private_key": keys[0].replace("\n", "\\n"),
        "card_base_url": "https://sava-fidelizacion.streamlit.app",
        "logo_url": LOGO_URL,
    }
    base.update(extra)
    return base


def test_setup_status_empty_lists_every_missing_field_by_name():
    status = wallet.setup_status(None)
    assert not status.active and "todavía no está configurado" in status.summary
    assert len(status.missing) == 5 and status.missing[0].startswith("issuer_id")
    assert len(wallet.SETUP_STEPS) == 4
    assert wallet.SETUP_GUIDE == "docs/GOOGLE_WALLET.md"


def test_setup_status_partial_says_what_is_missing_without_values(keys):
    status = wallet.setup_status({"issuer_id": "3388000000012345678", "private_key": keys[0]})
    assert not status.active and status.summary == "Inactivo: faltan datos en Secrets."
    assert [m.split(" ")[0] for m in status.missing] == [
        "service_account_email",
        "card_base_url",
        "logo_url",
    ]
    assert keys[0] not in repr(status) and "3388000000012345678" not in repr(status)


def test_setup_status_active_and_per_business_logo(keys):
    assert wallet.setup_status(_section(keys)).active
    per_business = _section(keys, logo_url="", logos={"barberia": LOGO_URL})
    assert wallet.setup_status(per_business, "barberia").active
    assert not wallet.setup_status(per_business, "otro").active
    assert wallet.pass_logo_url(per_business, "barberia") == LOGO_URL
    assert wallet.pass_logo_url({"logo_url": "http://inseguro.co/l.png"}, "x") == ""
    assert wallet.pass_logo_url({"logos": "roto"}, "x") == ""


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"issuer_id": "abc"}, "solo números"),
        ({"card_base_url": "http://sava.co"}, "card_base_url"),
        ({"logo_url": "http://sava.co/l.png"}, "logo debe ser"),
    ],
)
def test_setup_status_explains_malformed_fields(keys, extra, message):
    status = wallet.setup_status(_section(keys, **extra))
    assert not status.active and message in status.summary
    assert keys[0] not in status.summary


def test_setup_status_survives_secrets_that_raise():
    class Exploding:
        def get(self, key):
            raise KeyError(key)

    assert not wallet.setup_status(Exploding()).active
