"""One way to tell the user that a save worked («Cambio guardado») or failed.

* ``notify_saved(kind)``: small toast right now (the page keeps running).
* ``flash_saved(kind)``: the same toast, shown after ``st.rerun()`` (kept in ``session_state``).
* ``guard_save(kind)``: wraps a save; on a store error it shows a clear error toast and an inline
  message, and the block's code after the failing call does not run. Nothing is shown as saved.

The words live in ``sava_loyalty.feedback`` (pure, tested).
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator

import streamlit as st

from sava_loyalty import feedback

_FLASH = "_sava_flash"


def _toast(notice: feedback.Notice) -> None:
    st.toast(notice.text, icon=notice.icon)


def notify_saved(kind: str = "") -> None:
    _toast(feedback.saved(kind))


def flash_saved(kind: str = "") -> None:
    """Remember the notice for the next run (use right before ``st.rerun()``)."""
    notice = feedback.saved(kind)
    st.session_state[_FLASH] = (notice.text, notice.icon)


def show_flash() -> None:
    """Show (once) the notice left by the previous run. Called at the start of every page."""
    pending = st.session_state.pop(_FLASH, None)
    if pending:
        st.toast(pending[0], icon=pending[1])


def notify_failed(exc: BaseException) -> None:
    notice = feedback.save_error(exc)
    _toast(notice)
    st.error(notice.text)


@contextlib.contextmanager
def guard_save() -> Iterator[None]:
    """Run a save; a store failure is explained on screen instead of breaking the page.

    Errors that are not about the store (bugs) still propagate, so they are never hidden.
    """
    try:
        yield
    except Exception as exc:
        if not feedback.is_save_error(exc):
            raise
        notify_failed(exc)
