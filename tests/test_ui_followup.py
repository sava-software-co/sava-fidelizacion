"""Smoke tests for the follow-up page (reminders and retention reports)."""

from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from sava_loyalty.clock import system_clock
from sava_loyalty.demo import seed_demo
from sava_loyalty.repository import ExcelRepository
from sava_loyalty.services import LoyaltyService

ROOT = Path(__file__).resolve().parent.parent
PAGE = str(ROOT / "pages/5_Seguimiento.py")
SECRETS = {"staff_pin": "1111", "admin_pin": "2222", "code_pepper": "pepper"}


def _secrets(path: Path, *, demo: bool) -> dict:
    repo = ExcelRepository(path)
    service = LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="y")
    if demo:
        seed_demo(repo, service, "barberia", system_clock())
    st.cache_resource.clear()
    return {**SECRETS, "excel_path": str(path)}


def _open(secrets: dict, pin: str = "2222") -> AppTest:
    at = AppTest.from_file(PAGE, default_timeout=15)
    at.secrets.update(secrets)
    at.run()
    at.text_input[0].set_value(pin)
    next(b for b in at.button if b.key != "refresh_btn").click().run()
    return at


@pytest.fixture
def demo(tmp_path) -> dict:
    return _secrets(tmp_path / "demo.xlsx", demo=True)


def test_page_is_admin_pin_gated(demo) -> None:
    at = _open(demo, pin="1111")  # the counter PIN is not enough
    assert not at.exception
    assert any("PIN incorrecto" in e.value for e in at.error)
    assert len(at.tabs) == 0


def test_reminders_list_whatsapp_buttons_per_customer(demo) -> None:
    at = _open(demo)
    assert not at.exception
    assert len(at.tabs) == 2
    buttons = [b for b in at.get("link_button") if b.proto.label == "Abrir en WhatsApp"]
    # Demo: customer 1 has the reward ready and customer 5 is one stamp away.
    urls = [b.proto.url for b in buttons]
    assert any(u.startswith("https://wa.me/573000000001?text=") for u in urls)
    assert any(u.startswith("https://wa.me/573000000005?text=") for u in urls)
    assert any("Premio listo" in m.value for m in at.markdown)


def test_marking_a_reminder_as_sent_hides_it(demo) -> None:
    at = _open(demo)
    before = len([b for b in at.get("link_button") if b.proto.label == "Abrir en WhatsApp"])
    at.checkbox[0].check().run()
    assert not at.exception
    after = len([b for b in at.get("link_button") if b.proto.label == "Abrir en WhatsApp"])
    assert after == before - 1
    at.toggle[0].set_value(True).run()
    shown = len([b for b in at.get("link_button") if b.proto.label == "Abrir en WhatsApp"])
    assert shown == before


def test_retention_reports_render_and_list_lapsed_customers(demo) -> None:
    at = _open(demo)
    assert any("Clientes que volvieron" in m.value for m in at.markdown)
    assert any("Premios entregados" in m.value for m in at.markdown)
    days = next(n for n in at.number_input if n.label == "Días sin venir")
    days.set_value(1).run()
    assert not at.exception
    labels = [b.proto.label for b in at.get("link_button")]
    assert "Escribirle por WhatsApp" in labels
    downloads = [b.proto.label for b in at.get("download_button")]
    assert "Descargar la lista (CSV)" in downloads
    assert any("se registraron y todavía no tienen" in c.value for c in at.caption)


def test_empty_business_shows_friendly_messages(tmp_path) -> None:
    path = tmp_path / "rule-only.xlsx"
    repo = ExcelRepository(path)
    service = LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="y")
    from sava_loyalty.models import Business

    business = Business(id="b", name="Negocio Vacío")
    service.save_business(business)
    service.create_rule(
        business, rule_type="visit", stamps_required=3, reward_description="Café gratis"
    )
    st.cache_resource.clear()
    at = _open({**SECRETS, "excel_path": str(path)})
    assert not at.exception
    assert any("nadie necesita recordatorio" in s.value for s in at.success)
    assert any("Todavía no hay sellos" in i.value for i in at.info)
