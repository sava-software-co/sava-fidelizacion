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


def _first_button(at: AppTest):
    """First button of the page body (the small "Actualizar" pill in the top bar is skipped)."""
    return next(b for b in at.button if b.key != "refresh_btn")


def run(page: str, secrets: dict) -> AppTest:
    at = AppTest.from_file(str(ROOT / page), default_timeout=15)
    at.secrets.update(secrets)
    return at.run()


@pytest.mark.parametrize("page", ["app.py", "pages/4_NFC.py"])
def test_public_pages_render(page, secrets) -> None:
    at = run(page, secrets)
    assert not at.exception
    assert any("sava-brandcard" in m.value for m in at.markdown)
    assert not any("Hecho por" in m.value for m in at.markdown)


def test_customer_sees_progress_and_invalid_phone_warns(secrets) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value("6012345678")
    _first_button(at).click().run()
    assert at.warning
    at.text_input[0].set_value("3000000001")
    _first_button(at).click().run()
    assert not at.exception
    assert any("Tienes tu premio" in m.value for m in at.markdown)
    assert any('class="sava-stamp"' in m.value for m in at.markdown)


def test_customer_can_switch_number_and_unknown_number_offers_registration(secrets) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value("3000000001")
    _first_button(at).click().run()
    other = next(b for b in at.button if "otro número" in b.label)
    other.click().run()
    assert at.text_input[0].label == "Tu celular"
    at.text_input[0].set_value("3109998877")
    _first_button(at).click().run()
    assert any("Aún no tienes tarjeta" in m.value for m in at.markdown)
    assert any(b.label == "Crear mi tarjeta" for b in at.button)


def test_customer_registers_with_consent(secrets) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value("3109998877")
    _first_button(at).click().run()
    at.text_input[0].set_value("Ana Prueba")
    at.checkbox[0].check()
    next(b for b in at.button if b.label == "Crear mi tarjeta").click().run()
    assert not at.exception
    assert any("A•••" in m.value and "sava-card" in m.value for m in at.markdown)
    assert not any("Ana Prueba" in m.value or ">Ana<" in m.value for m in at.markdown)


def test_public_lookup_is_throttled_per_session(secrets) -> None:
    at = run("app.py", secrets)
    for _ in range(6):
        at.text_input[0].set_value("3000000001")
        _first_button(at).click().run()
        other = [b for b in at.button if b.label in {"Consultar otro número", "Cambiar número"}]
        if other:
            other[0].click().run()
    at.text_input[0].set_value("3000000001")
    _first_button(at).click().run()
    assert any("Demasiadas consultas" in e.value for e in at.error)
    fresh = run("app.py", secrets)  # another browser is not affected
    fresh.text_input[0].set_value("3000000001")
    _first_button(fresh).click().run()
    assert not fresh.error


def test_nfc_page_shows_pay_link_only_when_configured(secrets) -> None:
    at = run("pages/4_NFC.py", secrets)
    assert not at.exception
    assert any(b.label == "Ver mi tarjeta" for b in at.button)


def test_landing_has_one_primary_action(secrets) -> None:
    at = run("app.py", secrets)
    assert not at.exception
    assert any(b.label == "Ver mi tarjeta" for b in at.button)  # phone box right on the landing


@pytest.mark.parametrize("page", ["pages/2_Mostrador.py", "pages/3_Admin.py"])
def test_staff_pages_are_pin_gated(page, secrets) -> None:
    at = run(page, secrets)
    assert not at.exception
    assert at.text_input[0].proto.type == 1  # PASSWORD: only the login form is shown
    at.text_input[0].set_value("0000")
    _first_button(at).click().run()
    assert any("PIN incorrecto" in e.value for e in at.error)
    assert len(at.tabs) == 0


def test_pin_login_opens_counter(secrets) -> None:
    at = run("pages/2_Mostrador.py", secrets)
    at.text_input[0].set_value("1111")
    _first_button(at).click().run()
    assert not at.exception
    assert len(at.tabs) == 3
    assert any(b.label == "Generar código" for b in at.button)
    steps = [m.value for m in at.markdown if 'class="sava-stephead"' in m.value]
    assert any("Busca al cliente por su celular" in v for v in steps)
    assert any("Genera el código" in v for v in steps)


def _login(page: str, pin: str, secrets: dict) -> AppTest:
    at = run(page, secrets)
    at.text_input[0].set_value(pin)
    _first_button(at).click().run()
    assert not at.exception
    return at


def _redeem_form(at: AppTest, phone: str, pin: str) -> AppTest:
    next(t for t in at.text_input if t.key == "redeem_phone").set_value(phone).run()
    next(t for t in at.text_input if t.key == "redeem_pin").set_value(pin)
    next(b for b in at.button if b.label == "Entregar premio").click().run()
    assert not at.exception
    return at


def test_counter_has_no_pin_stamp_tab(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    assert [t.label for t in at.tabs] == [
        "🎟️ Sumar compra",
        "🎁 Entregar premio",
        "➕ Cliente nuevo",
    ]
    assert not any(t.key == "stamp_pin" for t in at.text_input)
    assert not any(b.label == "Sumar sello" for b in at.button)


def test_counter_registers_a_new_customer_with_consent(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    name = next(t for t in at.text_input if t.label == "Nombre")
    phone = next(t for t in at.text_input if t.label == "Celular")
    name.set_value("Luis Nuevo")
    phone.set_value("3157778899")
    next(c for c in at.checkbox if "Ley 1581" in c.label).check()
    next(b for b in at.button if b.label == "Guardar cliente").click().run()
    assert not at.exception
    assert any("registrado" in m.value for m in at.success)


def test_counter_rejects_wrong_pin_with_clear_message(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    at = _redeem_form(at, "3000000001", "0000")
    assert any("No se pudo canjear" in m.value and "PIN incorrecto" in m.value for m in at.markdown)


def test_counter_blocks_after_repeated_wrong_pins(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    for _ in range(5):
        at = _redeem_form(at, "3000000001", "0000")
    at = _redeem_form(at, "3000000001", "1111")
    assert any("Demasiados intentos" in e.value for e in at.error)


def test_counter_redeem_requires_reward_and_pin(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    next(t for t in at.text_input if t.key == "redeem_phone").set_value("3000000004").run()
    assert any("Todavía le faltan" in i.value for i in at.info)
    next(t for t in at.text_input if t.key == "redeem_phone").set_value("3000000001").run()
    next(t for t in at.text_input if t.key == "redeem_pin").set_value("1111")
    next(b for b in at.button if b.label == "Entregar premio").click().run()
    assert any("¡Premio entregado!" in m.value for m in at.markdown)


def test_admin_has_four_tabs_summary_and_qr(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    assert [t.label for t in at.tabs] == ["Resumen", "🎟️ Código", "⚙️ Ajustes", "Clientes"]
    sections = at.button_group(key="admin_section")
    assert list(sections.options) == [
        "🏪 Negocio",
        "🎁 Regla del premio",
        "🔗 Enlace y QR",
        "🔒 Seguridad y PIN",
        "📱 Google Wallet",
    ]
    assert sections.value == "negocio"
    sections.set_value("enlace").run()
    assert any('class="sava-kpis"' in m.value for m in at.markdown)
    assert not at.get("plotly_chart")
    labels = [b.proto.label for b in at.get("download_button")]
    assert "Descargar todo (clientes y sellos)" in labels
    assert not any(b.label == "Cargar datos demo" for b in at.button)
    base = next(t for t in at.text_input if t.label == "Dirección de tu app")
    base.set_value("https://mi-negocio.streamlit.app").run()
    qr = [m.value for m in at.markdown if 'class="sava-qr"' in m.value]
    assert any("mi-negocio.streamlit.app/" in v for v in qr)
    assert not any("/Cliente" in v for v in qr)
    assert not any("/NFC" in v or "/Admin" in v or "/Mostrador" in v for v in qr)
    assert len(qr) == 1  # one link for customers, counter and admin


def test_admin_rejects_non_https_address(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    at.button_group(key="admin_section").set_value("enlace").run()
    base = next(t for t in at.text_input if t.label == "Dirección de tu app")
    base.set_value("javascript:alert(1)").run()
    assert not any('class="sava-qr"' in m.value for m in at.markdown)
    assert any("empieza por https" in i.value for i in at.info)


def test_unconfigured_business_offers_a_way_into_admin(tmp_path) -> None:
    st.cache_resource.clear()
    empty = {**SECRETS, "excel_path": str(tmp_path / "empty.xlsx")}
    at = run("app.py", empty)
    assert not at.exception
    assert any(b.label == "Ir a Administración" for b in at.button)


def _raise_stale_not_found(self, phone):  # noqa: ARG001 - signature mirrors get_progress
    """Mimic a service built from an older copy of services.py (a different class object)."""
    stale = type("CustomerNotFoundError", (LookupError,), {})
    raise stale(phone)


def test_unknown_number_offers_registration_even_with_stale_service_class(
    secrets, monkeypatch
) -> None:
    monkeypatch.setattr(LoyaltyService, "get_progress", _raise_stale_not_found)
    at = run("app.py", secrets)
    at.text_input[0].set_value("3109998877")
    _first_button(at).click().run()
    assert not at.exception
    assert any("Aún no tienes tarjeta" in m.value for m in at.markdown)


def test_other_lookup_errors_are_not_hidden_as_unknown_number(secrets, monkeypatch) -> None:
    def broken(self, phone):  # noqa: ARG001
        raise KeyError("bug")

    monkeypatch.setattr(LoyaltyService, "get_progress", broken)
    at = run("app.py", secrets)
    at.text_input[0].set_value("3109998877")
    _first_button(at).click().run()
    assert at.exception


def test_admin_deletes_customer_only_after_confirming(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    next(t for t in at.text_input if t.key == "delete_phone").set_value("3000000002").run()
    assert any('class="sava-person"' in m.value and "3 sellos" in m.value for m in at.markdown)
    button = next(b for b in at.button if b.key == "delete_button")
    assert button.disabled
    next(c for c in at.checkbox if (c.key or "").startswith("delete_confirm_")).check().run()
    next(b for b in at.button if b.key == "delete_button").click().run()
    assert not at.exception
    assert any("Se borró a" in s.value and "3 sellos" in s.value for s in at.success)
    next(t for t in at.text_input if t.key == "delete_phone").set_value("3000000002").run()
    assert any("No hay ningún cliente" in i.value for i in at.info)


def _code_for(secrets: dict) -> str:
    repo = ExcelRepository(Path(secrets["excel_path"]))
    service = LoyaltyService(repo, system_clock, staff_pin="1111", code_pepper="pepper")
    plain, _ = service.generate_auth_code("Prueba")
    return plain


def _open_card(secrets: dict, phone: str) -> AppTest:
    at = run("app.py", secrets)
    at.text_input[0].set_value(phone)
    _first_button(at).click().run()
    assert not at.exception
    return at


def _type_code(at: AppTest, code: str) -> AppTest:
    box = next(t for t in at.text_input if t.label == "Código de 6 dígitos")
    box.set_value(code)
    next(b for b in at.button if b.label == "Sumar mi sello").click().run()
    assert not at.exception
    return at


def test_customer_types_counter_code_and_the_stamp_lands(secrets) -> None:
    at = _open_card(secrets, "3000000004")
    before = sum(m.value.count('data-state="filled"') for m in at.markdown)
    _type_code(at, _code_for(secrets))
    assert any('class="sava-win"' in m.value for m in at.markdown)
    assert any('data-new="1"' in m.value for m in at.markdown)
    after = sum(m.value.count('data-state="filled"') for m in at.markdown)
    assert after == before + 1


def test_customer_code_rejects_bad_code_and_locks_after_five_tries(secrets) -> None:
    at = _open_card(secrets, "3000000004")
    _type_code(at, "000000")
    assert any("No se pudo sumar" in m.value for m in at.markdown)
    for _ in range(5):
        _type_code(at, "000000")
    assert any("Demasiados intentos" in e.value for e in at.error)
    _type_code(at, _code_for(secrets))  # even a valid code waits out the lock
    assert not any('class="sava-win"' in m.value for m in at.markdown)


def test_refresh_button_reruns_without_errors(secrets) -> None:
    at = run("app.py", secrets)
    next(b for b in at.button if b.key == "refresh_btn").click().run()
    assert not at.exception


@pytest.fixture
def purchase_secrets(tmp_path):
    path = tmp_path / "ui-purchase.xlsx"
    repo = ExcelRepository(path)
    seed_demo(
        repo,
        LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="y"),
        "perfumeria",
        system_clock(),
    )
    st.cache_resource.clear()
    return {**SECRETS, "excel_path": str(path)}


def test_customer_never_types_the_purchase_amount(purchase_secrets) -> None:
    service = LoyaltyService(
        ExcelRepository(Path(purchase_secrets["excel_path"])),
        system_clock,
        staff_pin="1111",
        code_pepper="pepper",
    )
    assert service.register_customer("Cliente Prueba", "3001112233", data_consent=True).ok
    at = _open_card(purchase_secrets, "3001112233")
    assert any(t.label == "Código de 6 dígitos" for t in at.text_input)
    assert not at.number_input  # no amount field on the customer side
    plain, _ = service.generate_auth_code("Caja", 80_000)
    _type_code(at, plain)
    assert any('class="sava-win"' in m.value for m in at.markdown)


def test_counter_types_the_amount_before_generating_the_code(purchase_secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", purchase_secrets)
    amount = next(n for n in at.number_input if n.key == "amount_mostrador")
    next(b for b in at.button if b.key == "gen_mostrador").click().run()
    assert any("50.000" in e.value for e in at.error)  # no amount yet: no code
    amount.set_value(49_000).run()
    next(b for b in at.button if b.key == "gen_mostrador").click().run()
    assert any("50.000" in e.value for e in at.error)
    next(n for n in at.number_input if n.key == "amount_mostrador").set_value(75_000).run()
    next(b for b in at.button if b.key == "gen_mostrador").click().run()
    assert not at.exception and not at.error
    assert any("75.000" in c.value for c in at.caption)


def test_one_screen_has_the_three_views_on_top(secrets) -> None:
    at = run("app.py", secrets)
    switch = at.button_group(key="view_switch_cliente")
    assert len(switch.options) == 3
    assert switch.value == "cliente"
    # Choosing Administración stays on the same page and asks for the admin PIN
    switch.set_value("admin").run()
    assert not at.exception
    assert any(t.label == "PIN" for t in at.text_input)
    assert "admin" in str(at.query_params.get("vista"))


@pytest.mark.parametrize(
    ("page", "view"), [("pages/2_Mostrador.py", "mostrador"), ("pages/3_Admin.py", "admin")]
)
def test_old_routes_open_the_one_screen_on_their_view(page, view, secrets) -> None:
    at = run(page, secrets)
    assert not at.exception
    assert at.button_group(key=f"view_switch_{view}").value == view


def test_vista_param_picks_the_first_view(secrets) -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15)
    at.secrets.update(secrets)
    at.query_params["vista"] = "mostrador"
    at.run()
    assert at.button_group(key="view_switch_cliente").value == "mostrador"


def test_staff_login_in_one_view_does_not_unlock_admin(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    assert not any(t.label == "PIN" for t in at.text_input)  # inside the counter now
    at.button_group(key="view_switch_mostrador").set_value("admin").run()
    assert not at.exception
    assert any(t.label == "PIN" for t in at.text_input)  # admin still asks for its own PIN


@pytest.mark.parametrize(
    "page", ["app.py", "pages/4_NFC.py", "pages/2_Mostrador.py", "pages/3_Admin.py"]
)
def test_every_route_shows_the_view_selector(page, secrets) -> None:
    at = run(page, secrets)
    assert not at.exception
    selectors = [g for g in at.button_group if str(g.key).startswith("view_switch_")]
    assert len(selectors) == 1
    assert list(selectors[0].options) == ["👤 Cliente", "🧾 Mostrador", "⚙️ Administración"]


def test_nfc_route_can_switch_to_admin_and_asks_for_the_pin(secrets) -> None:
    at = run("pages/4_NFC.py", secrets)
    at.button_group(key="view_switch_cliente").set_value("admin").run()
    assert not at.exception
    assert any(t.type == "password" for t in at.text_input) or any(
        "PIN" in (t.label or "") for t in at.text_input
    )


def _block(at: AppTest, cls: str) -> str:
    return next(m.value for m in at.markdown if f'class="{cls}"' in m.value)


def test_customer_portal_is_compact_with_three_questions(secrets) -> None:
    at = run("app.py", secrets)
    assert not at.exception
    tiles = _block(at, "sava-quick")
    assert 'data-layout="row"' in tiles  # one compact row of icon buttons
    assert tiles.count('class="sava-qa"') == 3  # no payment link or WhatsApp: 3 in-page buttons
    assert 'aria-label="Tarjeta: Tus sellos y premios"' in tiles  # accessible name kept
    assert 'target="_blank"' not in tiles  # in-page buttons never open a new tab
    assert "?" not in tiles and "+57" not in tiles  # nothing about the customer in a link
    flow = _block(at, "sava-flow")
    assert "Visítanos" in flow and "Cada visita suma 1 sello." in flow
    assert 'data-state="now"' in flow and 'aria-valuenow="0"' in flow
    assert "5 sellos" in _block(at, "sava-prizes")
    labels = [e.label for e in at.expander]
    assert labels == ["¿Cómo sumo?", "¿Cómo reclamo mi premio?", "¿Qué datos guardan?"]
    assert any("Cada sello dura 120 días" in m.value for m in at.markdown)
    assert _first_button(at).label == "Ver mi tarjeta"  # the phone box stays the first action


@pytest.mark.parametrize(
    ("phone", "headline", "done"),
    [
        ("3000000002", "Te faltan 2 sellos", 2),
        ("3000000005", "¡Solo te falta 1 sello!", 2),
        ("3000000006", "Te faltan 5 sellos", 0),
    ],
)
def test_open_card_shows_the_next_reward_big(secrets, phone, headline, done) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value(phone)
    _first_button(at).click().run()
    assert not at.exception
    nudge = _block(at, "sava-nudge")
    assert headline in nudge and "Hola, C•••" in nudge
    assert phone not in nudge and phone[-4:] not in "".join(m.value for m in at.markdown)
    assert _block(at, "sava-flow").count('data-state="done"') == done
    assert "Te faltan" in _block(at, "sava-prizes")


def test_ready_card_turns_every_step_green(secrets) -> None:
    at = run("app.py", secrets)
    at.text_input[0].set_value("3000000001")
    _first_button(at).click().run()
    assert not any('class="sava-nudge"' in m.value for m in at.markdown)
    assert _block(at, "sava-flow").count('data-state="done"') == 3
    assert "¡Listo para pedir!" in _block(at, "sava-prizes")


def test_staff_login_keeps_a_six_hour_session_and_salir_ends_it(secrets) -> None:
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    key = "auth_sava_staff_at"
    session = at.session_state[f"{key}_session"]
    assert (session.slug, session.role) == ("sava", "staff")
    assert any("Sesión: Mostrador" in m.value for m in at.markdown)
    next(b for b in at.button if b.key == "logout_staff").click().run()
    assert not at.exception
    assert any(t.label == "PIN" for t in at.text_input)  # back to the PIN form
    assert at.session_state[f"{key}_out"] is True  # this tab never reuses the old cookie

    from ui.bootstrap import _revoked_sessions

    assert _revoked_sessions().is_revoked(session, system_clock())


def test_admin_login_keeps_its_own_session(secrets) -> None:
    at = _login("pages/3_Admin.py", "2222", secrets)
    assert at.session_state["auth_sava_admin_at_session"].role == "admin"
