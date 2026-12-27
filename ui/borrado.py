"""Admin widget: delete a customer on request (Ley 1581 de 2012). Logic lives in services."""

from __future__ import annotations

import streamlit as st

from sava_loyalty import html_blocks as blocks
from ui.bootstrap import Context, section
from ui.feedback import flash_saved, guard_save


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def render_customer_deletion(ctx: Context) -> None:
    """Find a customer by phone, show what would be removed, and delete only after confirming."""
    section("Borrar un cliente (Ley 1581)")
    st.caption(
        "Úsalo cuando un cliente pida que borren sus datos. Se borran su nombre, su celular, "
        "sus sellos y sus premios canjeados. No se puede deshacer."
    )
    done = st.session_state.pop("deletion_done", None)
    if done:
        st.success(done)
    phone = st.text_input(
        "Celular del cliente a borrar",
        placeholder="300 123 4567",
        max_chars=20,
        key="delete_phone",
    )
    if not phone.strip():
        return
    found = ctx.service.deletion_preview(phone)
    if found is None:
        st.info("No hay ningún cliente con ese celular.")
        return
    customer, stamps, redemptions = found
    st.markdown(
        blocks.person_html(
            customer.name,
            f"{_plural(stamps, 'sello', 'sellos')} · "
            f"{_plural(redemptions, 'premio canjeado', 'premios canjeados')}",
            "",
        ),
        unsafe_allow_html=True,
    )
    confirm = st.checkbox(
        f"Confirmo que {customer.first_name} pidió borrar sus datos "
        "y que esto no se puede deshacer",
        key=f"delete_confirm_{customer.id}",
    )
    if st.button(
        "Borrar cliente",
        type="primary",
        disabled=not confirm,
        width="stretch",
        key="delete_button",
    ):
        result = None
        with guard_save():
            result = ctx.service.delete_customer(phone)
        if result is None:
            return
        if result.ok:
            st.session_state["deletion_done"] = (
                f"Se borró a {result.name}: "
                f"{_plural(result.stamps_deleted, 'sello', 'sellos')} y "
                f"{_plural(result.redemptions_deleted, 'premio', 'premios')}."
            )
            st.session_state.pop("delete_phone", None)
            flash_saved("delete")
            st.rerun()
        else:
            st.error(result.message)
