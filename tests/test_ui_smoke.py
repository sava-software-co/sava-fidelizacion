"""Smoke tests: each page renders and the PIN gates hold (Streamlit AppTest)."""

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
SECRETS = {
    "staff_pin": "1111",
    "admin_pin": "2222",
    "code_pepper": "pepper",
    "nfc_enabled": True,
}


@pytest.fixture
def secrets(tmp_path):
    path = tmp_path / "ui.xlsx"
    repo = ExcelRepository(path)
    seed_demo(
        repo,
        LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="y"),
        "barberia",
        system_clock(),
    )
    st.cache_resource.clear()
    return {**SECRETS, "excel_path": str(path)}


def run(page: str, secrets: dict) -> AppTest:
    at = AppTest.from_file(str(ROOT / page), default_timeout=15)
    at.secrets.update(secrets)
    return at.run()


@pytest.mark.parametrize("page", ["app.py", "pages/1_Cliente.py", "pages/4_NFC.py"])
def test_public_pages_render(page, secrets) -> None:
    at = run(page, secrets)
    assert not at.exception
    assert any("Hecho por SAVA Software" in m.value for m in at.markdown)


def test_customer_sees_progress_and_invalid_phone_warns(secrets) -> None:
    at = run("pages/1_Cliente.py", secrets)
    at.text_input[0].set_value("3000000001").run()
    assert any("Tienes tu premio" in m.value for m in at.markdown)
    at.text_input[0].set_value("6012345678").run()
    assert at.warning


@pytest.mark.parametrize("page", ["pages/2_Mostrador.py", "pages/3_Admin.py"])
def test_staff_pages_are_pin_gated(page, secrets) -> None:
    at = run(page, secrets)
    assert not at.exception
    assert at.text_input[0].proto.type == 1  # PASSWORD: only the login form is shown
    at.text_input[0].set_value("0000")
    at.button[0].click().run()
    assert any("PIN incorrecto" in e.value for e in at.error)
    assert len(at.tabs) == 0


def test_pin_login_opens_counter(secrets) -> None:
    at = run("pages/2_Mostrador.py", secrets)
    at.text_input[0].set_value("1111")
    at.button[0].click().run()
    assert not at.exception
    assert len(at.tabs) == 3
