"""No action sends people to another tab, view or page, and nothing they typed is lost."""

from __future__ import annotations

import pytest

from sava_loyalty.github_store import GitHubError
from sava_loyalty.services import LoyaltyService
from tests.test_ui_compact import _code, _login, _toasts, run, secrets  # noqa: F401


def _button(at, label: str):
    return next(b for b in at.button if b.label == label)


def _field(at, label: str):
    return next(t for t in at.text_input if t.label == label)


def test_open_tab_survives_an_action_a_save_and_a_reload(secrets) -> None:  # noqa: F811
    at = _login("pages/3_Admin.py", "2222", secrets)
    at.session_state["tabs_admin"] = "⚙️ Ajustes"
    at.run()
    at.button_group(key="admin_section").set_value("regla").run()  # first action after the PIN
    assert at.session_state["tabs_admin"] == "⚙️ Ajustes"
    _field(at, "Premio").set_value("Corte y barba").run()
    _button(at, "Guardar regla").click().run()
    assert not at.exception and "Regla guardada" in _toasts(at)
    assert at.session_state["tabs_admin"] == "⚙️ Ajustes"
    assert at.button_group(key="admin_section").value == "regla"
    assert at.query_params["tab"] == ["ajustes"] or at.query_params["tab"] == "ajustes"


def test_a_reload_opens_the_tab_in_the_address(secrets) -> None:  # noqa: F811
    from streamlit.testing.v1 import AppTest

    from tests.test_ui_compact import ROOT

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    at.secrets.update(secrets)
    at.query_params["vista"], at.query_params["tab"] = "mostrador", "nuevo"
    at.run()
    at.text_input[0].set_value("1111")
    next(b for b in at.button if b.label == "Entrar").click().run()
    assert at.session_state["tabs_counter"] == "➕ Cliente nuevo"


def test_changing_view_keeps_what_was_typed_and_salir_clears_it(secrets) -> None:  # noqa: F811
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    _field(at, "¿Quién atiende?").set_value("Salo").run()
    _field(at, "Celular del cliente").set_value("3000000004").run()
    switch = "view_switch_mostrador"
    at.button_group(key=switch).set_value("cliente").run()
    at.run()
    at.button_group(key=switch).set_value("mostrador").run()
    assert _field(at, "¿Quién atiende?").value == "Salo"
    assert _field(at, "Celular del cliente").value == "3000000004"
    _button(at, "Salir").click().run()
    at.text_input[0].set_value("1111")
    _button(at, "Entrar").click().run()
    assert _field(at, "¿Quién atiende?").value == ""
    assert _field(at, "Celular del cliente").value == ""


def test_a_rejected_new_customer_keeps_the_fields(secrets) -> None:  # noqa: F811
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    _field(at, "Nombre").set_value("Luis Nuevo")
    _field(at, "Celular").set_value("3157778899")
    _button(at, "Guardar cliente").click().run()  # forgot the consent
    assert any("No se pudo guardar" in m.value for m in at.markdown)
    assert _field(at, "Nombre").value == "Luis Nuevo"
    next(c for c in at.checkbox if "Ley 1581" in c.label).check()
    _button(at, "Guardar cliente").click().run()
    assert "Cliente guardado" in _toasts(at)
    assert _field(at, "Nombre").value == ""  # ready for the next one


def test_follow_up_opens_and_closes_without_leaving_administracion(secrets) -> None:  # noqa: F811
    at = _login("pages/3_Admin.py", "2222", secrets)
    at.button(key="admin_followup_btn").click().run()
    assert not at.exception
    assert any(b.proto.label == "Abrir en WhatsApp" for b in at.get("link_button"))
    at.button(key="followup_back").click().run()
    assert len(at.tabs) == 4


def test_used_code_only_changes_its_own_box(secrets) -> None:  # noqa: F811
    at = _login("pages/2_Mostrador.py", "1111", secrets)
    at.button(key="gen_mostrador").click().run()
    shown = at.session_state["last_code_mostrador"]
    assert any('<div class="sava-code">' in m.value for m in at.markdown)
    customer = run("app.py", secrets)
    customer.text_input[0].set_value("3000000004")
    _button(customer, "Ver mi tarjeta").click().run()
    _field(customer, "Código de 6 dígitos").set_value(shown["plain"])
    _button(customer, "Sumar mi sello").click().run()
    at.run()
    assert any("Código usado" in s.value for s in at.success)
    # The box itself, not its class name or digits: the stylesheet is markdown too and has both.
    assert not any('<div class="sava-code">' in m.value for m in at.markdown)


def test_unreadable_data_offers_a_retry_instead_of_a_broken_page(secrets, monkeypatch) -> None:  # noqa: F811
    def down(self):  # noqa: ARG001
        raise GitHubError("No se pudo conectar con GitHub.")

    with monkeypatch.context() as patch:
        patch.setattr(LoyaltyService, "get_active_rule", down)
        at = run("app.py", secrets)
        assert not at.exception
        assert any("No pudimos abrir los datos" in m.value for m in at.markdown)
    at.button(key="retry_store").click().run()
    assert any(b.label == "Ver mi tarjeta" for b in at.button)


@pytest.mark.parametrize("empty", ["", "abc"])
def test_an_empty_code_is_not_counted_as_a_failed_try(secrets, empty) -> None:  # noqa: F811
    at = run("app.py", secrets)
    at.text_input[0].set_value("3000000004")
    _button(at, "Ver mi tarjeta").click().run()
    for _ in range(7):
        _field(at, "Código de 6 dígitos").set_value(empty)
        _button(at, "Sumar mi sello").click().run()
    _field(at, "Código de 6 dígitos").set_value(_code(secrets))
    _button(at, "Sumar mi sello").click().run()
    assert "Sello guardado" in _toasts(at)
