"""Counter page for staff: generate one-time codes, register stamps, redeem rewards."""

from __future__ import annotations

from datetime import timedelta

import streamlit as st

from sava_loyalty.money import format_cop
from sava_loyalty.services import RECEIPT_DISCLAIMER
from ui.bootstrap import page_setup, render_footer, require_role

ctx, business = page_setup("Mostrador")
require_role(ctx, "staff", "Mostrador")
rule = ctx.service.get_active_rule()
if rule is None:
    st.warning("Primero configura la regla en **Admin**.")
    render_footer()
    st.stop()

staff_label = st.sidebar.text_input("Tu nombre (para el registro)", max_chars=40, key="staff_label")
tab_code, tab_stamp, tab_redeem = st.tabs(
    ["1 · Generar código", "2 · Sumar sello", "3 · Canjear premio"]
)


# ------------------------------------------------------------------ 1. generate code
@st.fragment(run_every="1s")
def code_panel() -> None:
    shown = st.session_state.get("last_code")
    if not shown:
        return
    remaining = shown["expires_at"] - ctx.clock()
    if remaining <= timedelta(0):
        st.session_state.pop("last_code")
        st.warning("El código venció. Genera uno nuevo.")
        return
    secs = int(remaining.total_seconds())
    st.markdown(f'<div class="sava-code">{shown["plain"]}</div>', unsafe_allow_html=True)
    st.progress(
        min(secs / (business.code_ttl_minutes * 60), 1.0),
        text=f"Vence en {secs // 60}:{secs % 60:02d}",
    )


with tab_code:
    st.write("Genera el código **después** del corte o la compra y entrégalo para sumar el sello.")
    if st.button("Generar código", type="primary", use_container_width=True):
        plain, auth = ctx.service.generate_auth_code(staff_label)
        st.session_state["last_code"] = {"plain": plain, "expires_at": auth.expires_at}
    code_panel()

# ------------------------------------------------------------------ 2. register stamp
with tab_stamp:
    with st.form("stamp_form", clear_on_submit=False):
        phone = st.text_input("Celular del cliente", placeholder="300 123 4567", max_chars=20)
        code = st.text_input("Código de 6 dígitos", max_chars=6)
        amount = None
        if rule.rule_type == "purchase":
            amount = st.number_input(
                f"Valor de la compra (COP, mínimo {format_cop(rule.min_purchase_cop or 0)})",
                min_value=0,
                value=0,
                step=1000,
            )
        go = st.form_submit_button("Sumar sello", type="primary")
    if go:
        result = ctx.service.register_stamp(
            phone, code, int(amount) if amount is not None else None, staff_label
        )
        if result.ok:
            st.success(result.receipt)
            if result.progress.reward_available:
                st.balloons()
                st.info(f"🎁 El cliente ya tiene su premio: {rule.reward_description}.")
        else:
            st.error(result.message)
    if st.button("Registrar cliente nuevo"):
        st.session_state["new_customer"] = True
    if st.session_state.get("new_customer"):
        with st.form("new_customer_form"):
            name = st.text_input("Nombre", max_chars=80)
            new_phone = st.text_input("Celular", max_chars=20)
            consent = st.checkbox(
                "El cliente autoriza el tratamiento de sus datos (Ley 1581 de 2012)"
            )
            save = st.form_submit_button("Guardar cliente")
        if save:
            res = ctx.service.register_customer(name, new_phone, consent)
            if res.ok:
                st.success(f"Cliente {res.customer.first_name} registrado.")
                st.session_state["new_customer"] = False
            else:
                st.error(res.message)

# ------------------------------------------------------------------ 3. redeem
with tab_redeem:
    with st.form("redeem_form"):
        r_phone = st.text_input("Celular del cliente", key="redeem_phone", max_chars=20)
        r_pin = st.text_input("Confirma con tu PIN", type="password", key="redeem_pin")
        redeem = st.form_submit_button("Canjear premio", type="primary")
    if redeem:
        if ctx.limiter.is_blocked("staff"):
            st.error("Demasiados intentos. Espera unos minutos.")
        else:
            res = ctx.service.redeem_reward(r_phone, r_pin, staff_label)
            if res.reason and res.reason.value == "PIN_INVALIDO":
                ctx.limiter.record_failure("staff")
            if res.ok:
                ctx.limiter.reset("staff")
                st.success(res.receipt)
            else:
                st.error(res.message)
    st.caption(RECEIPT_DISCLAIMER)

render_footer()
