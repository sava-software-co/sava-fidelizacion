"""0.12: «Cambio guardado» notices, the spinning refresh icon, the admin sections and Google
Wallet end to end (Streamlit AppTest)."""

from __future__ import annotations

from pathlib import Path

import jwt
import pytest
import streamlit as st
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from streamlit.testing.v1 import AppTest

from sava_loyalty.clock import system_clock
from sava_loyalty.demo import seed_demo
from sava_loyalty.github_store import GitHubError
from sava_loyalty.repository import ExcelRepository
from sava_loyalty.services import LoyaltyService

ROOT = Path(__file__).resolve().parent.parent
SECRETS = {"staff_pin": "1111", "admin_pin": "2222", "code_pepper": "pepper"}


@pytest.fixture
def secrets(tmp_path):
    path = tmp_path / "compact.xlsx"
    repo = ExcelRepository(path)
    seed_demo(
        repo,
        LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="y"),
        "barberia",
        system_clock(),
    )
    st.cache_resource.clear()
    return {**SECRETS, "excel_path": str(path)}


@pytest.fixture(scope="module")
def wallet_keys() -> tuple[str, bytes]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return private, public


def _wallet(private_pem: str) -> dict:
    return {
        "google_wallet": {
            "issuer_id": "3388000000000000000",
            "service_account_email": "signer@demo.iam.gserviceaccount.com",
            "private_key": private_pem,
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


def _login(page: str, pin: str, secrets: dict) -> AppTest:
    at = run(page, secrets)
    at.text_input[0].set_value(pin)
    _first_button(at).click().run()
    assert not at.exception
    return at


def _toasts(at: AppTest) -> list[str]:
    return [t.value for t in at.toast]


def _code(secrets: dict) -> str:
    repo = ExcelRepository(Path(secrets["excel_path"]))
    plain, _ = LoyaltyService(
        repo, system_clock, staff_pin="1111", code_pepper="pepper"
    ).generate_auth_code("Caja")
    return plain


def test_refresh_button_has_a_material_icon_that_spins_on_hover(secrets) -> None:
    import theme

    at = run("app.py", secrets)
    button = next(b for b in at.button if b.key == "refresh_btn")
    assert button.label == "Actualizar" and button.proto.icon == ":material/refresh:"
    css = theme.css()
    assert ':is(:hover, :focus-visible) [data-testid="stIconMaterial"]' in css
    assert "rotate(360deg)" in css
    reduced = css[css.rindex("prefers-reduced-motion") :]
    assert 'stIconMaterial"]' in reduced and "transform: none" in reduced


def test_customer_stamp_shows_cambio_guardado_after_the_redraw(secrets) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value("3000000004")
    _first_button(at).click().run()
    next(t for t in at.text_input if t.label == "Código de 6 dígitos").set_value(_code(secrets))
    next(b for b in at.button if b.label == "Sumar mi sello").click().run()
    assert not at.exception
    assert "Sello guardado" in _toasts(at)
    assert any('class="sava-win"' in m.value for m in at.markdown)


def test_counter_saves_show_a_notice_and_a_failed_save_says_so(secrets, monkeypatch) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    next(t for t in at.text_input if t.label == "Nombre").set_value("Luis Nuevo")
    next(t for t in at.text_input if t.label == "Celular").set_value("3157778899")
    next(c for c in at.checkbox if "Ley 1581" in c.label).check()
    next(b for b in at.button if b.label == "Guardar cliente").click().run()
    assert "Cliente guardado" in _toasts(at)

    next(t for t in at.text_input if t.key == "redeem_phone").set_value("3000000001").run()
    assert any("El premio está listo" in m.value for m in at.markdown)
    next(t for t in at.text_input if t.key == "redeem_pin").set_value("1111")
    next(b for b in at.button if b.label == "Entregar premio").click().run()
    assert "Premio entregado y guardado" in _toasts(at)

    def offline(*_a, **_k):
        raise GitHubError("No se pudo conectar con GitHub.")

    monkeypatch.setattr(LoyaltyService, "register_customer", offline)
    next(t for t in at.text_input if t.label == "Nombre").set_value("Otra Persona")
    next(t for t in at.text_input if t.label == "Celular").set_value("3157770000")
    next(c for c in at.checkbox if "Ley 1581" in c.label).check()
    next(b for b in at.button if b.label == "Guardar cliente").click().run()
    assert not at.exception  # the page keeps working
    assert any("NO se guardó" in e.value for e in at.error)
    assert any("NO se guardó" in t for t in _toasts(at))
    assert "Cliente guardado" not in _toasts(at)


def test_counter_generating_a_code_says_it_is_ready(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    next(b for b in at.button if b.key == "gen_mostrador").click().run()
    assert not at.exception
    assert "Código listo" in _toasts(at)


def test_admin_business_and_security_saves_flash_and_persist(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    next(b for b in at.button if b.label == "Guardar negocio").click().run()
    assert not at.exception
    assert "Datos del negocio guardados" in _toasts(at)
    at.button_group(key="admin_section").set_value("seguridad").run()
    assert any("La sesión se cierra sola" in m.value for m in at.markdown)
    ttl = next(n for n in at.number_input if n.label == "Vigencia del código (minutos)")
    ttl.set_value(5)
    next(b for b in at.button if b.label == "Guardar seguridad").click().run()
    assert not at.exception
    assert "Seguridad guardada" in _toasts(at)
    assert ExcelRepository(Path(secrets["excel_path"])).get_business().code_ttl_minutes == 5
    assert at.button_group(key="admin_section").value == "seguridad"  # stays where you were


def test_admin_rule_save_flashes(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    at.button_group(key="admin_section").set_value("regla").run()
    next(b for b in at.button if b.label == "Guardar regla").click().run()
    assert not at.exception
    assert "Regla guardada" in _toasts(at)


def test_admin_deleting_a_customer_flashes(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    next(t for t in at.text_input if t.key == "delete_phone").set_value("3000000002").run()
    next(c for c in at.checkbox if (c.key or "").startswith("delete_confirm_")).check().run()
    next(b for b in at.button if b.key == "delete_button").click().run()
    assert "Cliente borrado" in _toasts(at)


def test_admin_wallet_panel_without_setup_lists_the_four_steps(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    at.button_group(key="admin_section").set_value("wallet").run()
    assert not at.exception
    status = next(m.value for m in at.markdown if 'class="sava-status"' in m.value)
    assert 'data-state="wait"' in status and "todavía no está activo" in status
    steps = next(m.value for m in at.markdown if 'class="sava-checklist"' in m.value)
    assert steps.count('class="sava-check-item') == 4
    assert "Google Pay &amp; Wallet Console" in steps
    assert any("docs/GOOGLE_WALLET.md" in c.value for c in at.caption)
    assert any("Agregar a pantalla de inicio" in m.value for m in at.markdown)  # iPhone tip


def test_admin_wallet_panel_when_active_never_shows_secret_values(secrets, wallet_keys) -> None:
    at = _login("pages/3_Admin.py", "2222", {**secrets, **_wallet(wallet_keys[0])})
    at.button_group(key="admin_section").set_value("wallet").run()
    status = next(m.value for m in at.markdown if 'class="sava-status"' in m.value)
    assert 'data-state="ok"' in status and "Google Wallet activo" in status
    page = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
    assert "3388000000000000000" not in page and "PRIVATE KEY" not in page
    assert "signer@demo" not in page
    assert not any('class="sava-checklist"' in m.value for m in at.markdown)


def test_wallet_save_link_end_to_end(secrets, wallet_keys) -> None:
    at = run("app.py", {**secrets, **_wallet(wallet_keys[0])})
    at.text_input[0].set_value("3000000002")
    _first_button(at).click().run()
    assert not at.exception
    link = next(e for e in at.get("link_button") if e.proto.label == "Guardar en Google Wallet")
    url = link.proto.url
    assert url.startswith("https://pay.google.com/gp/v/save/")
    claims = jwt.decode(
        url.rsplit("/", 1)[1], wallet_keys[1], algorithms=["RS256"], audience="google"
    )
    assert claims["typ"] == "savetowallet"
    obj = claims["payload"]["loyaltyObjects"][0]
    assert obj["classId"].startswith("3388000000000000000.")
    assert "3000000002" not in url and "3000000002" not in str(claims)  # never the phone


def test_malformed_wallet_secrets_never_break_the_customer_card(secrets) -> None:
    broken = {"google_wallet": {**_wallet("x")["google_wallet"], "issuer_id": "abc"}}
    at = run("app.py", {**secrets, **broken})
    at.text_input[0].set_value("3000000002")
    _first_button(at).click().run()
    assert not at.exception
    assert not any(e.proto.label == "Guardar en Google Wallet" for e in at.get("link_button"))
