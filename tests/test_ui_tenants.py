"""Several businesses in one app: links and isolation (AppTest)."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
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


def test_deep_links_open_the_right_business(env) -> None:
    made = env["made"]
    at = _submit(run("pages/3_Admin.py", env, "tienda-dos"), made.admin_pin)
    assert not at.exception and "Tienda Dos" in _texts(at)
    at = _submit(run("pages/3_Admin.py", env, "tienda-dos"), "2222")  # SAVA's admin PIN
    assert "PIN incorrecto" in _texts(at)


def test_businesses_are_not_managed_from_this_app() -> None:
    """Creating businesses and changing PINs lives only in SAVA Master."""
    assert not list((ROOT / "pages").glob("*Negocios*"))


def test_admin_suggests_the_registered_name_for_a_new_business(env) -> None:
    from ui import bootstrap

    run("app.py", env)
    made = bootstrap.shared().directory.create("Café Tres", "cafe-tres")
    at = _submit(run("pages/3_Admin.py", env, "cafe-tres"), made.admin_pin)
    assert not at.exception
    assert next(t for t in at.text_input if t.label == "Nombre del negocio").value == "Café Tres"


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


@pytest.mark.parametrize("page", ["pages/2_Mostrador.py", "pages/3_Admin.py"])
def test_master_key_opens_every_business_and_is_never_mentioned(env, page) -> None:
    env["secrets"]["MASTER_PASSWORD"] = "invented-master-7"
    for slug in (None, "tienda-dos"):
        at = run(page, env, slug)
        assert "maestra" not in _texts(at).lower()
        _submit(at, "invented-master-8")
        assert "PIN incorrecto" in _texts(at)
        _submit(at, "invented-master-7")
        assert not at.exception
        assert "Sesión:" in _texts(at)
        at.secrets["MASTER_PASSWORD"] = "another-master-9"  # changing it ends the session
        at.run()
        assert "Sesión:" not in _texts(at)


def test_without_master_key_only_the_pins_open(env) -> None:
    at = _submit(run("pages/3_Admin.py", env), "invented-master-7")
    assert "PIN incorrecto" in _texts(at)


def test_hashed_master_key_opens_and_expires_after_30_idle_minutes(env) -> None:
    salt = bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", b"invented-master-7", salt, 1000).hex()
    env["secrets"]["MASTER_PASSWORD"] = f"pbkdf2$1000${salt.hex()}${digest}"
    at = _submit(run("pages/3_Admin.py", env, "tienda-dos"), "invented-master-7")
    assert "Sesión:" in _texts(at)
    key = "auth_tienda-dos_admin_at_support"
    assert "auth_tienda-dos_admin_at_session" not in at.session_state  # the browser keeps nothing
    mark, used = at.session_state[key]
    at.session_state[key] = (mark, used - timedelta(minutes=31))
    at.run()
    assert "Sesión:" not in _texts(at)


def test_damaged_master_key_opens_nothing_and_the_pins_still_work(env) -> None:
    env["secrets"]["MASTER_PASSWORD"] = "pbkdf2$1000$zz$zz"
    at = _submit(run("pages/3_Admin.py", env), "invented-master-7")
    assert "PIN incorrecto" in _texts(at)
    assert "Sesión:" in _texts(_submit(at, "2222"))


def test_master_key_never_approves_a_stamp_from_the_customer_card(env) -> None:
    env["secrets"]["MASTER_PASSWORD"] = "invented-master-7"
    directory = TenantDirectory(
        LocalBlobStore(env["dir"] / "negocios.json"),
        Tenant(slug=DEFAULT_SLUG, name="SAVA", data_path="x", is_default=True),
        system_clock,
        data_dir=str(env["dir"]),
        default_pins=("1111", "2222"),
    )
    assert not directory.check_pin("tienda-dos", "staff", "invented-master-7")


def test_master_key_cap_is_shared_by_every_business_and_role(env) -> None:
    from ui.bootstrap import shared

    env["secrets"]["MASTER_PASSWORD"] = "invented-master-7"
    at = _submit(run("pages/3_Admin.py", env), "invented-master-8")
    for _ in range(29):  # the rest of the failures come from other links and roles
        shared().master.record_failure("master")
    assert "PIN incorrecto" in _texts(_submit(at, "invented-master-7"))
    other = _submit(run("pages/2_Mostrador.py", env, "tienda-dos"), "invented-master-7")
    assert "PIN incorrecto" in _texts(other)
    assert "Sesión:" in _texts(_submit(at, "2222"))  # the business still gets in


def test_every_support_login_is_recorded_and_a_failure_never_blocks_it(env) -> None:
    env["secrets"]["MASTER_PASSWORD"] = "invented-master-7"
    log = env["dir"] / "soporte.json"
    _submit(run("pages/3_Admin.py", env), "2222")
    assert not log.exists()
    _submit(run("pages/3_Admin.py", env), "invented-master-7")
    _submit(run("pages/2_Mostrador.py", env, "tienda-dos"), "invented-master-7")
    entries = json.loads(log.read_text(encoding="utf-8"))
    assert len(entries) == 2
    assert "tienda-dos" in entries[1]["ingreso"] and entries[1]["fecha"]
    log.write_text("damaged", encoding="utf-8")
    assert "Sesión:" in _texts(_submit(run("pages/3_Admin.py", env), "invented-master-7"))
