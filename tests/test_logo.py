"""The business logo lives with its data: it survives restarts and never crosses businesses."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import pytest
import streamlit as st
from PIL import Image

from sava_loyalty import logo as logos
from sava_loyalty.card import bottle_card_html, stamp_card_html
from sava_loyalty.models import Business
from sava_loyalty.repository import ExcelRepository
from tests.test_ui_tenants import _submit, env, run  # noqa: F401 - env is a fixture
from ui import bootstrap


def _image(color: str = "red", size: tuple[int, int] = (900, 300), kind: str = "PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, kind)
    return out.getvalue()


def test_prepare_redraws_as_a_small_png() -> None:
    png = logos.prepare(_image(kind="JPEG"))
    img = Image.open(io.BytesIO(png))
    assert img.format == "PNG" and max(img.size) == 512
    assert logos.is_stored(logos.reference(png))
    assert logos.reference(png) != logos.reference(logos.prepare(_image("blue")))


@pytest.mark.parametrize("raw", [b"no es una imagen", b"", b"x" * (logos.MAX_BYTES + 1)])
def test_prepare_rejects_bad_files(raw: bytes) -> None:
    with pytest.raises(ValueError):
        logos.prepare(raw)


def test_file_sits_beside_the_data() -> None:
    assert logos.file_for("data/negocios/ana.xlsx") == "data/negocios/ana-logo.png"


def _set_logo(env, monkeypatch) -> str:  # noqa: F811
    tenant = env["made"].tenant
    cfg = SimpleNamespace(storage_backend="excel")
    monkeypatch.setattr(bootstrap, "shared", lambda: SimpleNamespace(meter=None))
    reference = bootstrap.save_logo(SimpleNamespace(config=cfg, tenant=tenant), _image())
    monkeypatch.undo()
    repo = ExcelRepository(tenant.data_path)
    repo.save_business(Business(id="biz_dos", name="Tienda Dos", logo_path=reference))
    return reference


def test_logo_is_shown_after_a_restart_and_only_in_its_business(env, monkeypatch) -> None:  # noqa: F811
    _set_logo(env, monkeypatch)
    assert (env["dir"] / "negocios" / "tienda-dos-logo.png").is_file()
    st.cache_resource.clear()  # what a restart does
    at = _submit(run("pages/2_Mostrador.py", env, "tienda-dos"), env["made"].staff_pin)
    assert not at.exception
    assert any('<img src="data:image/png' in m.value for m in at.markdown)
    main = run("app.py", env)
    assert not any('src="data:image/png' in m.value for m in main.markdown)


def test_missing_logo_never_closes_the_page(env, monkeypatch) -> None:  # noqa: F811
    _set_logo(env, monkeypatch)
    (env["dir"] / "negocios" / "tienda-dos-logo.png").unlink()
    st.cache_resource.clear()
    at = run("app.py", env, "tienda-dos")
    assert not at.exception and any("Tienda Dos" in m.value for m in at.markdown)


def test_seal_is_a_light_copy_of_the_logo() -> None:
    small = logos.seal(logos.prepare(_image(size=(900, 600))))
    assert Image.open(io.BytesIO(small)).size == (168, 112)


def test_earned_stamps_carry_the_logo_and_the_image_travels_once() -> None:
    uri = "data:image/png;base64,QUJD"
    for card in (
        stamp_card_html(2, 4, "#D3A840", "Premio", seal=uri),
        bottle_card_html(2, 4, "Premio", seal=uri),
    ):
        assert card.count(uri) == 1 and 'data-seal="1"' in card
    for card in (stamp_card_html(2, 4, "#D3A840", "Premio"), bottle_card_html(2, 4, "Premio")):
        assert "data-seal" not in card and "--seal" not in card
    assert "x')" not in stamp_card_html(1, 4, "#D3A840", "Premio", seal="x')")


@pytest.mark.parametrize("broken", [False, True])
def test_a_new_business_starts_with_the_logo_left_by_master(env, monkeypatch, broken) -> None:  # noqa: F811
    tenant = env["made"].tenant
    data = Path(tenant.data_path)
    data.unlink()  # created in SAVA Master, never opened yet
    png = logos.prepare(_image())
    data.with_name("tienda-dos-logo.png").write_bytes(b"roto" if broken else png)
    at = _submit(run("pages/3_Admin.py", env, "tienda-dos"), env["made"].admin_pin)
    at.session_state["tabs_admin"] = "⚙️ Ajustes"
    at.run()
    next(b for b in at.button if b.label == "Guardar negocio").click().run()
    assert not at.exception
    saved = ExcelRepository(data).get_business()
    assert saved is not None
    assert saved.logo_path == ("" if broken else logos.reference(png))
