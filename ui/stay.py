"""Keeps people where they are: no action may send them to another tab or lose what they typed.

* ``sticky_tabs``: tabs whose open tab is remembered by the server and written in the address, so
  saving, changing view or reloading the page never goes back to the first one.
* ``keep_typed``: Streamlit forgets a field as soon as its view is not drawn; this keeps it.
* ``op_token`` / ``new_op``: one id per operation, so a double tap is never saved twice.
"""

from __future__ import annotations

import secrets
from collections.abc import Iterable, Mapping

import streamlit as st

TAB_PARAM = "tab"
# Staff fields that must still be there when you come back from another view.
TYPED = ("staff_label", "amount_mostrador", "redeem_phone", "amount_admin")


def sticky_tabs(name: str, tabs: Mapping[str, str]) -> list:
    """``st.tabs`` for ``{slug: label}``. The open one survives saves, view changes and reloads."""
    key, memo = f"tabs_{name}", f"tabs_{name}_last"
    labels = list(tabs.values())
    if st.session_state.get(key) not in labels:
        asked = str(st.query_params.get(TAB_PARAM, "")).strip().lower()
        remembered = st.session_state.get(memo) or tabs.get(asked)
        st.session_state[key] = remembered if remembered in labels else labels[0]
    drawn = st.tabs(labels, key=key, on_change="rerun")
    current = st.session_state[key]
    st.session_state[memo] = current
    set_tab_param(next(slug for slug, label in tabs.items() if label == current))
    return list(drawn)


def set_tab_param(slug: str | None) -> None:
    """Write the open tab in the address (``None`` removes it)."""
    if slug is None:
        if TAB_PARAM in st.query_params:
            del st.query_params[TAB_PARAM]
    elif st.query_params.get(TAB_PARAM) != slug:
        st.query_params[TAB_PARAM] = slug


def keep_typed(keys: Iterable[str] = TYPED) -> None:
    """Bring back fields whose view was not on screen. Call it at the start of every run."""
    memo: dict[str, object] = st.session_state.setdefault("_typed", {})
    for key in keys:
        if key in st.session_state:
            memo[key] = st.session_state[key]
        elif key in memo:
            st.session_state[key] = memo[key]


def forget_typed() -> None:
    """«Salir»: the next person at this device starts with empty fields."""
    for key in ("_typed", *TYPED):
        st.session_state.pop(key, None)


def op_token(name: str) -> str:
    """Id of the operation being filled in. It only changes with :func:`new_op`."""
    return st.session_state.setdefault(f"_op_{name}", secrets.token_hex(8))


def new_op(name: str) -> None:
    """The operation is finished and shown: the next one gets another id (and empty fields)."""
    st.session_state.pop(f"_op_{name}", None)
