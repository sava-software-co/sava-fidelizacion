"""Several businesses in one app: links, isolation and the SAVA "Negocios" page (AppTest)."""

from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from sava_loyalty.clock import system_clock
from sava_loyalty.demo import seed_demo
from sava_loyalty.models import Business
from sava_loyalty.repository import ExcelRepository
from sava_loyalty.services import LoyaltyService
from sava_loyalty.tenants import DEFAULT_SLUG, LocalBlobStore, Tenant, TenantDirectory
from tests.test_ui_compact import _wallet, wallet_keys  # noqa: F401, F811 - fixture reused here

ROOT = Path(__file__).resolve().parent.parent
SECRETS = {
    "staff_pin": "1111",
    "admin_pin": "2222",
    "sava_master_pin": "9999",
    "code_pepper": "pepper",
}


@pytest.fixture
def env(tmp_path):
    main = tmp_path / "loyalty.xlsx"
    repo = ExcelRepository(main)
    seed_demo(
        repo,
        LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="y"),
        "barberia",
        system_clock(),
    )
    st.cache_resource.clear()
    directory = TenantDirectory(
        LocalBlobStore(tmp_path / "negocios.json"),
        Tenant(slug=DEFAULT_SLUG, name="SAVA", data_path=str(main), is_default=True),
        system_clock,
        data_dir=str(tmp_path),
        default_pins=("1111", "2222"),
    )
    made = directory.create("Tienda Dos", "tienda-dos")
    other = ExcelRepository(Path(made.tenant.data_path))
    other.save_business(Business(id="biz_dos", name="Tienda Dos"))
    return {"secrets": {**SECRETS, "excel_path": str(main)}, "made": made, "dir": tmp_path}


def run(page: str, env: dict, slug: str | None = None, at: AppTest | None = None) -> AppTest:
    if at is None:
        at = AppTest.from_file(str(ROOT / page), default_timeout=20)
        at.secrets.update(env["secrets"])
    if slug is not None:
        at.query_params["n"] = slug
    return at.run()


def _submit(at: AppTest, pin: str) -> AppTest:
    at.text_input[0].set_value(pin)
    next(b for b in at.button if b.key != "refresh_btn").click().run()
    return at


def _texts(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown) + " ".join(e.value for e in at.error)


def test_unknown_link_shows_notice_and_creates_nothing(env) -> None:
    at = run("app.py", env, "no-existe")
    assert not at.exception
    assert "Este enlace no es válido" in _texts(at)
    assert not (env["dir"] / "negocios" / "no-existe.xlsx").exists()


def test_each_business_has_its_own_pins(env) -> None:
    made = env["made"]
    at = _submit(run("pages/2_Mostrador.py", env, "tienda-dos"), "1111")  # main PIN
    assert "PIN incorrecto" in _texts(at)
    at = _submit(run("pages/2_Mostrador.py", env, "tienda-dos"), made.staff_pin)
    assert not at.exception and "Sesión" in _texts(at)  # logged in (no rule yet: no tabs)
    at = _submit(run("pages/2_Mostrador.py", env), made.staff_pin)  # main business
    assert "PIN incorrecto" in _texts(at)


def test_login_does_not_carry_over_to_another_business(env) -> None:
    at = _submit(run("pages/3_Admin.py", env), "2222")
    assert len(at.tabs) > 0
    at = run("pages/3_Admin.py", env, "tienda-dos", at=at)  # same browser, other link
    assert len(at.tabs) == 0
    assert at.text_input[0].proto.type == 1  # back to the PIN form


def test_customers_are_not_shared(env) -> None:
    st.cache_resource.clear()
    main_repo = ExcelRepository(Path(env["secrets"]["excel_path"]))
    phone = main_repo.list_customers()[0].phone_e164[-10:]
    at = run("app.py", env, "tienda-dos")
    assert not at.exception
    assert "Tienda Dos" in _texts(at) or "configurado" in " ".join(i.value for i in at.info)
    assert (env["dir"] / "negocios" / "tienda-dos.xlsx").exists()
    other = ExcelRepository(env["dir"] / "negocios" / "tienda-dos.xlsx")
    assert other.list_customers() == []
    assert all(c.phone_e164[-10:] != phone for c in other.list_customers())


def test_paused_business_is_closed(env) -> None:
    at = run("app.py", env)  # builds the shared directory
    from ui import bootstrap

    bootstrap.shared().directory.set_active("tienda-dos", False)
    at = run("pages/2_Mostrador.py", env, "tienda-dos")
    assert "está en pausa" in _texts(at)
    assert len(at.text_input) == 0


def test_negocios_page_is_for_sava_only_and_creates_a_business(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "1111")  # staff PIN is not enough
    assert "PIN incorrecto" in _texts(at)
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    assert not at.exception
    form = {t.label: t for t in at.text_input}
    form["Nombre del negocio"].set_value("Café Tres")
    next(b for b in at.button if b.label == "Crear negocio").click().run()
    assert not at.exception
    shown = [c.value for c in at.code]
    assert len(shown) >= 2 and shown[0].isdigit() and len(shown[0]) == 6
    assert (env["dir"] / "negocios" / "cafe-tres.xlsx").exists()
    assert ExcelRepository(env["dir"] / "negocios" / "cafe-tres.xlsx").get_business().name == (
        "Café Tres"
    )
    next(b for b in at.button if b.label == "Ya los anoté").click().run()
    assert "cafe-tres" in _texts(at)
    assert not any(c.value == shown[0] for c in at.code)  # PINs are shown only once


def _fill(at: AppTest, **fields: str) -> None:
    by_label = {t.label: t for t in at.text_input}
    for label, value in fields.items():
        by_label[label].set_value(value)


def test_negocios_rejects_the_admin_pin_and_stays_closed_without_its_own(env) -> None:
    """The demos share the admin PIN: it must never open the page that changes every client's PINs."""
    at = _submit(run("pages/6_Negocios.py", env), "2222")
    assert "PIN incorrecto" in _texts(at)
    env["secrets"].pop("sava_master_pin", None)
    st.cache_resource.clear()
    at = run("pages/6_Negocios.py", env)
    assert not at.text_input and "sava_master_pin" in _texts(at)


def test_negocios_creates_a_demo_with_chosen_pins(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    _fill(
        at,
        **{
            "Nombre del negocio": "Aroma Viva",
            "PIN del mostrador (opcional)": "482913",
            "PIN de administración (opcional)": "71940362",
        },
    )
    next(s for s in at.selectbox if s.label == "Datos de ejemplo").select("Perfumería")
    next(b for b in at.button if b.label == "Crear negocio").click().run()
    assert not at.exception
    assert [c.value for c in at.code][:2] == ["482913", "71940362"]
    data = ExcelRepository(env["dir"] / "negocios" / "aroma-viva.xlsx")
    assert data.get_business().name == "Aroma Viva"
    assert len(data.list_customers()) == 6
    # the chosen PINs open that business and nothing else
    at = _submit(run("pages/2_Mostrador.py", env, "aroma-viva"), "482913")
    assert not at.exception and "Sesión" in _texts(at)
    at = _submit(run("pages/3_Admin.py", env, "aroma-viva"), "71940362")
    assert not at.exception and "Aroma Viva" in _texts(at)
    at = _submit(run("pages/3_Admin.py", env, "aroma-viva"), "2222")
    assert "PIN incorrecto" in _texts(at)


def _preset_button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def test_preset_buttons_create_the_two_named_demos(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    assert {b.label for b in at.button} >= {"Crear Perfumes Demo", "Crear Celulares Demo"}
    by_key = {t.key: t for t in at.text_input if t.key}
    by_key["preset_staff_perfumeria"].set_value("482913")
    by_key["preset_admin_perfumeria"].set_value("71940362")
    _preset_button(at, "Crear Perfumes Demo").click().run()
    assert not at.exception
    assert [c.value for c in at.code][:2] == ["482913", "71940362"]
    perfumes = ExcelRepository(env["dir"] / "negocios" / "perfumes-demo.xlsx")
    assert perfumes.get_business().name == "Perfumes Demo"
    assert len(perfumes.list_customers()) == 6
    next(b for b in at.button if b.label == "Ya los anoté").click().run()
    # the second demo, with generated PINs
    _preset_button(at, "Crear Celulares Demo").click().run()
    assert not at.exception
    staff, admin = [c.value for c in at.code][:2]
    assert len(staff) == 6 and len(admin) == 8
    cel = ExcelRepository(env["dir"] / "negocios" / "celulares-demo.xlsx")
    assert cel.get_business().name == "Celulares Demo"
    assert (
        "vidrio templado"
        in ExcelRepository(env["dir"] / "negocios" / "celulares-demo.xlsx")
        .list_rules()[0]
        .reward_description.lower()
    )
    # each demo opens with its own PINs and nobody else's
    at = _submit(run("pages/2_Mostrador.py", env, "celulares-demo"), staff)
    assert not at.exception and "Sesión" in _texts(at)
    at = _submit(run("pages/2_Mostrador.py", env, "perfumes-demo"), staff)
    assert "PIN incorrecto" in _texts(at)


def test_preset_cannot_be_created_twice(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    _preset_button(at, "Crear Perfumes Demo").click().run()
    next(b for b in at.button if b.label == "Ya los anoté").click().run()
    assert "Crear Perfumes Demo" not in {b.label for b in at.button}
    assert "ya creado" in _texts(at)
    assert "Crear Celulares Demo" in {b.label for b in at.button}


def test_negocios_creates_celulares_demo_and_rejects_weak_pins(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    _fill(at, **{"Nombre del negocio": "Tecno Plus", "PIN del mostrador (opcional)": "123456"})
    next(b for b in at.button if b.label == "Crear negocio").click().run()
    assert any("fácil de adivinar" in e.value for e in at.error)
    assert not (env["dir"] / "negocios" / "tecno-plus.xlsx").exists()
    _fill(at, **{"PIN del mostrador (opcional)": ""})
    next(s for s in at.selectbox if s.label == "Datos de ejemplo").select("Celulares y tecnología")
    next(b for b in at.button if b.label == "Crear negocio").click().run()
    assert not at.exception
    data = ExcelRepository(env["dir"] / "negocios" / "tecno-plus.xlsx")
    assert data.get_business().name == "Tecno Plus"
    assert len(data.list_customers()) == 6


def test_deep_links_open_the_right_business(env) -> None:
    made = env["made"]
    at = _submit(run("pages/3_Admin.py", env, "tienda-dos"), made.admin_pin)
    assert not at.exception and "Tienda Dos" in _texts(at)
    at = _submit(run("pages/3_Admin.py", env, "tienda-dos"), "2222")  # SAVA's admin PIN
    assert "PIN incorrecto" in _texts(at)


def test_negocios_page_shows_one_link_per_business(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    address = next(t for t in at.text_input if t.label == "Dirección de la app")
    address.set_value("https://sava-fidelizacion.streamlit.app").run()
    assert not at.exception
    codes = [c.value for c in at.code]
    assert "https://sava-fidelizacion.streamlit.app/?n=tienda-dos" in codes
    assert not any("/Mostrador" in c or "/Admin" in c or "/NFC" in c for c in codes)


def test_negocios_shows_github_capacity_and_warns_near_the_limit(env) -> None:
    at = _submit(run("pages/6_Negocios.py", env), "9999")
    assert any("Sin escrituras" in c.value for c in at.caption)
    from sava_loyalty.write_meter import WARN_AT
    from ui import bootstrap

    for _ in range(WARN_AT):
        bootstrap.shared().meter.record("org/datos", "negocios/tienda-dos.xlsx")
    at = run("pages/6_Negocios.py", env, at=at)
    assert not at.exception
    assert any("más de" in w.value and "guardados por hora" in w.value for w in at.warning)
    assert any("negocios/tienda-dos.xlsx" in c.value for c in at.caption)


def _github_cfg(**extra):
    from sava_loyalty.config import AppConfig

    return AppConfig.from_mapping(
        {
            "staff_pin": "1111",
            "admin_pin": "2222",
            "code_pepper": "p",
            "storage_backend": "github",
            "github_repo": "org/datos",
            "github_token": "tok",
            "github_path": "data/loyalty.xlsx",
            **extra,
        }
    )


def test_partition_is_off_by_default_and_never_applies_to_the_main_business(monkeypatch) -> None:
    from sava_loyalty.github_store import HttpGitHubClient
    from sava_loyalty.partitioned_store import PartitionedClient
    from ui import bootstrap

    monkeypatch.setattr(bootstrap, "GitHubRepository", lambda client: client)
    assert _github_cfg().github_partitioned is False
    assert isinstance(
        bootstrap._build_repo(_github_cfg(), "data/negocios/a.xlsx"), HttpGitHubClient
    )

    on = _github_cfg(github_partitioned=True)
    assert on.github_partitioned is True
    assert isinstance(
        bootstrap._build_repo(on, None), HttpGitHubClient
    )  # main business: one file, as always
    client = bootstrap._build_repo(on, "data/negocios/a.xlsx")
    assert isinstance(client, PartitionedClient) and client.folder == "data/negocios/a"


def test_client_business_never_shows_google_wallet(env, wallet_keys) -> None:  # noqa: F811
    repo = ExcelRepository(env["dir"] / "negocios" / "tienda-dos.xlsx")
    service = LoyaltyService(repo, system_clock, staff_pin="x", code_pepper="pepper")
    service.create_rule(
        repo.get_business(), rule_type="visit", stamps_required=5, reward_description="Regalo"
    )
    assert service.register_customer("Ana", "3009998877", True).ok
    env["secrets"].update(_wallet(wallet_keys[0]))  # configured, and still hidden for clients
    st.cache_resource.clear()

    card = run("app.py", env, "tienda-dos")
    card.text_input[0].set_value("3009998877")
    next(b for b in card.button if b.key != "refresh_btn").click().run()
    assert not card.exception
    assert 'class="sava-card"' in _texts(card)
    assert not any("Wallet" in e.proto.label for e in card.get("link_button"))

    admin = _submit(run("pages/3_Admin.py", env, "tienda-dos"), env["made"].admin_pin)
    options = list(admin.button_group(key="admin_section").options)
    assert len(options) == 4 and not any("Wallet" in option for option in options)
