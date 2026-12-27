"""UI: stamps worth the purchase value on the customer, counter and admin screens (AppTest)."""

from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from sava_loyalty import stamp_value as sv
from sava_loyalty.clock import system_clock
from sava_loyalty.models import Business
from sava_loyalty.repository import ExcelRepository
from sava_loyalty.services import LoyaltyService

ROOT = Path(__file__).resolve().parent.parent
PHONE = "3001234567"
SECRETS = {"staff_pin": "1111", "admin_pin": "2222", "code_pepper": "pepper"}


def _setup(tmp_path, *, stamp_value: bool) -> dict:
    path = tmp_path / "sv.xlsx"
    svc = LoyaltyService(ExcelRepository(path), system_clock, staff_pin="1111", code_pepper="p")
    business = Business(id="sava", name="SAVA Chips")
    svc.save_business(business)
    if stamp_value:
        fields = sv.rule_fields(stamp_value_cop=40_000, stamps_for_reward=3, reward="Chip gratis")
        svc.create_rule(business, min_hours_between_stamps=0, **fields)
    else:
        svc.create_rule(
            business,
            rule_type="purchase",
            stamps_required=3,
            reward_description="Chip gratis",
            min_purchase_cop=40_000,
            min_hours_between_stamps=0,
        )
    svc.register_customer("Ana Pérez", PHONE, True)
    assert svc.stamp_with_pin(PHONE, "1111", amount_cop=70_000).ok
    st.cache_resource.clear()
    return {**SECRETS, "excel_path": str(path)}


@pytest.fixture
def secrets(tmp_path):
    return _setup(tmp_path, stamp_value=True)


def run(page: str, secrets: dict) -> AppTest:
    at = AppTest.from_file(str(ROOT / page), default_timeout=20)
    at.secrets.update(secrets)
    return at.run()


def _first_button(at: AppTest):
    return next(b for b in at.button if b.key != "refresh_btn")


def _login(page: str, secrets: dict, pin: str) -> AppTest:
    at = run(page, secrets)
    at.text_input[0].set_value(pin)
    _first_button(at).click().run()
    assert not at.exception
    return at


def test_customer_sees_partial_stamp_and_points(secrets) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value(PHONE)
    _first_button(at).click().run()
    assert not at.exception
    card = next(m.value for m in at.markdown if 'class="sava-stamps"' in m.value)
    assert 'data-state="partial"' in card and "--fill:75%" in card
    assert ">1,75/3<" in card and "70 de 120 puntos" in card
    assert any("Te faltan 1,25 sellos" in m.value for m in at.markdown)
    assert any("2 compras de $40.000 o 1 de $50.000" in m.value for m in at.markdown)
    assert any(b.label == "Sumar mi sello" for b in at.button)


def test_counter_shows_what_the_purchase_gives(secrets) -> None:
    at = _login("pages/2_Mostrador.py", secrets, "1111")
    amount = next(n for n in at.number_input if n.key == "amount_mostrador")
    amount.set_value(70_000).run()
    assert not at.exception
    assert any(i.value == "Esta compra suma 70 puntos = 1,75 sellos." for i in at.info)
    next(t for t in at.text_input if t.key == "redeem_phone").set_value(PHONE).run()
    assert any("Todavía no completa el premio: 1,75 sellos" in i.value for i in at.info)


def test_admin_switches_purchase_stamps_to_value_mode(tmp_path) -> None:
    secrets = _setup(tmp_path, stamp_value=False)
    at = _login("pages/3_Admin.py", secrets, "2222")
    at.button_group(key="admin_section").set_value("regla").run()
    radio = next(r for r in at.radio if r.label == "Tipo de regla")
    radio.set_value("Sellos según el valor de la compra").run()
    assert not at.exception
    stamp_value = next(n for n in at.number_input if n.label.startswith("Valor de un sello"))
    assert stamp_value.value == 40_000  # taken from the old minimum purchase
    facts = next(m.value for m in at.markdown if "Compra de $70.000" in m.value)
    assert "70 puntos · 1,75 sellos" in facts and "120 puntos" in facts
    assert any("El premio sale con $120.000 en compras." in c.value for c in at.caption)
    assert any("siguen valiendo" in c.value for c in at.caption)
    next(b for b in at.button if b.label == "Guardar regla").click().run()
    assert not at.exception
    repo = ExcelRepository(secrets["excel_path"])
    rule = repo.get_rule(repo.get_business().active_rule_id)
    assert (
        rule.is_stamp_value and rule.reward_stamps == 3 and rule.reward_description == "Chip gratis"
    )
    st.cache_resource.clear()
    svc = LoyaltyService(repo, system_clock, staff_pin="1111", code_pepper="p")
    assert svc.get_progress(PHONE).points == 40  # the old stamp kept its value


def test_admin_cap_and_invalid_values(secrets) -> None:
    at = _login("pages/3_Admin.py", secrets, "2222")
    at.button_group(key="admin_section").set_value("regla").run()
    radio = next(r for r in at.radio if r.label == "Tipo de regla")
    assert radio.value == "Sellos según el valor de la compra"
    next(c for c in at.checkbox if c.label.startswith("Poner un máximo")).check().run()
    cap = next(n for n in at.number_input if n.label == "Máximo de sellos por compra")
    assert cap.value == 2
    facts = next(m.value for m in at.markdown if "Compra de $120.000" in m.value)
    assert "80 puntos · 2 sellos" in facts
    next(n for n in at.number_input if n.label.startswith("Pesos de compra")).set_value(3000).run()
    assert any("múltiplo" in w.value for w in at.warning)
    next(b for b in at.button if b.label == "Guardar regla").click().run()
    assert any("múltiplo" in e.value for e in at.error)


def test_follow_up_lists_stamps(tmp_path) -> None:
    secrets = _setup(tmp_path, stamp_value=True)
    repo = ExcelRepository(secrets["excel_path"])
    svc = LoyaltyService(repo, system_clock, staff_pin="1111", code_pepper="p")
    assert svc.stamp_with_pin(PHONE, "1111", amount_cop=70_000).ok  # 140 points: reward ready
    st.cache_resource.clear()
    at = _login("pages/5_Seguimiento.py", secrets, "2222")
    assert any("3,5 sellos (140 puntos)" in m.value for m in at.markdown)
