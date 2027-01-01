"""Reads a cookie of this site from inside the browser.

Streamlit Community Cloud removes the app's cookies before they reach the server, so
``st.context.cookies`` is empty there even though the browser holds them. A tiny invisible
component reads ONE cookie by name and sends its value through the app's own connection.
What arrives is untrusted, exactly like a cookie header: the caller must always verify it.
"""

from __future__ import annotations

import streamlit as st

_JS = """
export default function ({ data, setStateValue }) {
  const start = data.name + "=";
  const found = document.cookie.split(";").map((c) => c.trim()).find((c) => c.startsWith(start));
  setStateValue("answer", { value: found ? found.slice(start.length) : "" });
}
"""
_reader = st.components.v2.component("sava_cookie_reader", js=_JS)
_ANSWERS = "_browser_cookies"


def ask(slot, name: str) -> None:
    """Ask the browser once per session. ``slot`` must be a container drawn on every run."""
    answers = st.session_state.setdefault(_ANSWERS, {})
    if name in answers or _header_cookie(name):
        return
    with slot:
        result = _reader(key=f"read_{name}", data={"name": name}, on_answer_change=lambda: None)
    answer = result.get("answer")
    if answer is not None:
        value = answer.get("value")
        answers[name] = value if isinstance(value, str) else ""


def read(name: str) -> str | None:
    """Cookie value, ``""`` when the browser has none, ``None`` while it has not answered yet."""
    return _header_cookie(name) or st.session_state.get(_ANSWERS, {}).get(name)


def forget(name: str) -> None:
    """The value was rejected: do not offer it again in this session."""
    st.session_state.setdefault(_ANSWERS, {})[name] = ""


def _header_cookie(name: str) -> str | None:
    try:
        value = st.context.cookies.get(name)
    except Exception:  # noqa: BLE001 - no browser context (tests, scripts)
        return None
    return value if isinstance(value, str) else None
