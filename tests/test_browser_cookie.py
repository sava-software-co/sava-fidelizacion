"""The login survives a reload where the host hides the app's cookies from the server."""

from __future__ import annotations

import pytest

from sava_loyalty import staff_session
from tests.test_ui_compact import _login, run, secrets  # noqa: F401
from ui import browser_cookie


def _labels(at) -> list[str]:
    return [b.label for b in at.button]


def _reload(secrets, answers):  # noqa: F811
    """A new browser session whose browser already answered with these cookies."""
    from streamlit.testing.v1 import AppTest

    from tests.test_ui_compact import ROOT

    new = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    new.secrets.update(secrets)
    new.query_params["vista"] = "mostrador"
    new.session_state["_browser_cookies"] = answers
    return new.run()


@pytest.fixture
def token_and_name(secrets, monkeypatch):  # noqa: F811
    seen: list[tuple[str, str]] = []
    real = staff_session.set_cookie_script

    def spy(name, token, life):
        seen.append((name, token))
        return real(name, token, life)

    monkeypatch.setattr(staff_session, "set_cookie_script", spy)
    _login("pages/2_Mostrador.py", "1111", secrets)
    return seen[-1]


def test_the_browser_answer_reopens_the_session(secrets, token_and_name) -> None:  # noqa: F811
    name, token = token_and_name
    at = _reload(secrets, {name: token})
    assert not at.exception
    assert "Salir" in _labels(at) and "Entrar" not in _labels(at)


@pytest.mark.parametrize("bad", ["", "inventada", "a.b"])
def test_an_answer_that_does_not_verify_asks_for_the_pin(secrets, token_and_name, bad) -> None:  # noqa: F811
    name, _ = token_and_name
    at = _reload(secrets, {name: bad})
    assert not at.exception
    assert "Entrar" in _labels(at) and "Salir" not in _labels(at)
    assert at.session_state["_browser_cookies"][name] == ""


def test_no_answer_yet_is_not_the_same_as_no_cookie(monkeypatch) -> None:
    monkeypatch.setattr(browser_cookie.st, "session_state", {})
    assert browser_cookie.read("sava_fid_x") is None
    browser_cookie.forget("sava_fid_x")
    assert browser_cookie.read("sava_fid_x") == ""
