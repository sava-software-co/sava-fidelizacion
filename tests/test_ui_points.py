"""UI: points program with tiered rewards and the Google Wallet button (Streamlit AppTest)."""

from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from streamlit.testing.v1 import AppTest

from sava_loyalty.clock import system_clock
from sava_loyalty.models import Business
from sava_loyalty.repository import ExcelRepository
from sava_loyalty.services import LoyaltyService

ROOT = Path(__file__).resolve().parent.parent
PHONE = "3001234567"
SECRETS = {"staff_pin": "1111", "admin_pin": "2222", "code_pepper": "pepper"}


@pytest.fixture
def secrets(tmp_path):
    path = tmp_path / "points.xlsx"
    repo = ExcelRepository(path)
    svc = LoyaltyService(repo, system_clock, staff_pin="1111", code_pepper="pepper")
    business = Business(id="cafe", name="Café Puntos")
    svc.save_business(business)
    svc.create_rule(
        business,
        rule_type="points",
        stamps_required=1,
        reward_description="x",
        cop_per_point=1000,
        tiers="50|Café gratis;120|Almuerzo gratis",
    )
    svc.register_customer("Ana Pérez", PHONE, True)
    assert svc.stamp_with_pin(PHONE, "1111", amount_cop=130_000).ok
    st.cache_resource.clear()
    return {**SECRETS, "excel_path": str(path)}


def _wallet_secrets() -> dict:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    return {
        "google_wallet": {
            "issuer_id": "3388000000000000000",
            "service_account_email": "signer@demo.iam.gserviceaccount.com",
            "private_key": pem,
            "origins": ["https://demo.streamlit.app"],
            "card_base_url": "https://demo.streamlit.app",
            "logo_url": "https://demo.streamlit.app/app/static/sava-icon.png",
        }
    }


def run(page: str, secrets: dict) -> AppTest:
    at = AppTest.from_file(str(ROOT / page), default_timeout=20)
    at.secrets.update(secrets)
    return at.run()


def _first_button(at: AppTest):
    return next(b for b in at.button if b.key != "refresh_btn")


def _open_card(secrets: dict) -> AppTest:
    at = run("app.py", secrets)
    at.text_input[0].set_value(PHONE)
    _first_button(at).click().run()
    assert not at.exception
    return at


def _link_labels(at: AppTest) -> list[str]:
    return [getattr(e, "proto", None) and e.proto.label for e in at.get("link_button")]


def test_customer_sees_points_and_tiers(secrets) -> None:
    at = _open_card(secrets)
    card = next(m.value for m in at.markdown if 'class="sava-points"' in m.value)
    assert ">130<small>puntos" in card
    assert "Café gratis" in card and "Almuerzo gratis" in card
    assert any("Cada $1.000 de compra suma 1 punto" in m.value for m in at.markdown)
    assert any(b.label == "Sumar mi compra" for b in at.button)  # can keep earning
    assert "Guardar en Google Wallet" not in _link_labels(at)  # not configured: hidden
    assert any("iPhone" in e.label for e in at.expander)


def test_wallet_button_shows_when_configured(secrets) -> None:
    at = _open_card({**secrets, **_wallet_secrets()})
    assert "Guardar en Google Wallet" in _link_labels(at)
    url = next(e.proto.url for e in at.get("link_button") if e.proto.label.startswith("Guardar"))
    assert url.startswith("https://pay.google.com/gp/v/save/")
    assert PHONE not in url


def test_counter_redeems_a_chosen_tier(secrets) -> None:
    at = run("pages/2_Mostrador.py", secrets)
    at.text_input[0].set_value("1111")
    _first_button(at).click().run()
    next(t for t in at.text_input if t.key == "redeem_phone").set_value(PHONE).run()
    assert any("130 puntos" in m.value for m in at.markdown)
    tier = next(r for r in at.radio if r.key == "redeem_tier")
    assert tier.value == 1  # the best affordable reward is preselected
    tier.set_value(0).run()
    next(t for t in at.text_input if t.key == "redeem_pin").set_value("1111")
    next(b for b in at.button if b.label == "Entregar premio").click().run()
    assert not at.exception
    assert any("¡Premio entregado!" in m.value and "Café gratis" in m.value for m in at.markdown)


def test_admin_can_configure_points_rule(secrets) -> None:
    at = run("pages/3_Admin.py", secrets)
    at.text_input[0].set_value("2222")
    _first_button(at).click().run()
    assert not at.exception
    at.button_group(key="admin_section").set_value("regla").run()
    rule_radio = next(r for r in at.radio if r.label == "Tipo de regla")
    assert rule_radio.value.startswith("Puntos por compra")
    assert any(n.label == "Pesos de compra por cada punto (COP)" for n in at.number_input)
    next(t for t in at.text_input if t.key == "tier_txt_2").set_value("Bono especial").run()
    next(n for n in at.number_input if n.key == "tier_pts_2").set_value(300).run()
    next(b for b in at.button if b.label == "Guardar regla").click().run()
    assert not at.exception
    repo = ExcelRepository(secrets["excel_path"])
    rule = repo.get_rule(repo.get_business().active_rule_id)
    assert [t.reward for t in rule.tier_list] == ["Café gratis", "Almuerzo gratis", "Bono especial"]


def test_customer_view_has_guide_and_quick_actions(secrets, tmp_path) -> None:
    repo = ExcelRepository(secrets["excel_path"])
    b = repo.get_business()
    from dataclasses import replace

    repo.save_business(
        replace(b, whatsapp="3222074527", payment_url="https://savasoftware.streamlit.app/pagar")
    )
    st.cache_resource.clear()
    at = run("pages/4_NFC.py", secrets)
    assert not at.exception
    qa = next(m.value for m in at.markdown if 'class="sava-quick"' in m.value)
    assert "Pagar" in qa and "Escríbenos" in qa and "wa.me/573222074527" in qa
    assert any("Cada $1.000 de compra suma 1 punto." in m.value for m in at.markdown)
    for anchor in ("#mi-tarjeta", "#como-sumo", "#preguntas"):
        assert f'href="{anchor}"' in qa  # 2 links of the business + 3 in-page buttons = 5
    assert qa.count('class="sava-qa"') == 5 and 'data-layout="row"' in qa
    for anchor in ("mi-tarjeta", "mis-premios", "como-sumo", "preguntas"):
        assert any(f'id="{anchor}"' in m.value for m in at.markdown)
    prizes = next(m.value for m in at.markdown if 'class="sava-prizes"' in m.value)
    assert "Café gratis" in prizes and "50 puntos" in prizes and "Te faltan" not in prizes
    flow = next(m.value for m in at.markdown if 'class="sava-flow"' in m.value)
    assert 'data-state="now"' in flow and 'data-state="done"' not in flow
    labels = [e.label for e in at.expander]
    assert "¿Cómo reclamo mi premio?" in labels and "¿Qué datos guardan?" in labels

    at.text_input[0].set_value(PHONE)
    next(b for b in at.button if b.label == "Ver mi tarjeta").click().run()
    assert not at.exception
    assert not any('class="sava-nudge"' in m.value for m in at.markdown)  # 130 points: all ready
    assert any("Tienes tu premio: Almuerzo gratis" in m.value for m in at.markdown)
    flow = next(m.value for m in at.markdown if 'class="sava-flow"' in m.value)
    assert flow.count('data-state="done"') == 3
    prizes = next(m.value for m in at.markdown if 'class="sava-prizes"' in m.value)
    assert prizes.count("¡Listo para canjear!") == 2
