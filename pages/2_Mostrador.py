"""Counter page for staff: customer codes, stamps confirmed with the staff PIN, rewards."""

from __future__ import annotations

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty.money import format_cop
from sava_loyalty.services import RECEIPT_DISCLAIMER
from ui.bootstrap import (
    STAFF,
    desk_only,
    page_setup,
    render_footer,
    require_role,
    session_id,
    two_pane,
)
from ui.components import code_generator, customer_preview, rule_facts

ctx, business = page_setup("Mostrador", audience=STAFF)
require_role(ctx, "staff", "Mostrador")
rule = ctx.service.get_active_rule()
if rule is None:
    st.warning("Primero configura la regla en **Admin**.")
    render_footer()
    st.stop()

main, side = two_pane((3, 2))
with main:
    staff_label = st.text_input(
        "¿Quién atiende?",
        max_chars=40,
        key="staff_label",
        placeholder="Tu nombre (queda en el registro)",
    )
    tab_code, tab_stamp, tab_redeem = st.tabs(["🎟️ Código", "✅ Sello con PIN", "🎁 Premio"])

    # ------------------------------------------------------------------ 0. code for the customer
    with tab_code:
        code_generator(ctx, business, staff_label, key="mostrador")

    # ------------------------------------------------------------------ 1. register stamp
    with tab_stamp:
        phone = st.text_input(
            "Celular del cliente",
            placeholder="300 123 4567",
            max_chars=20,
            key="stamp_phone",
            help="Escríbelo y pulsa Enter: verás quién es antes de sumar el sello.",
        )
        preview = customer_preview(ctx, phone)
        with st.form("stamp_form", clear_on_submit=True):
            amount = None
            if rule.rule_type == "purchase":
                amount = st.number_input(
                    "Valor de la compra (COP)",
                    min_value=0,
                    value=0,
                    step=1000,
                    help=f"Mínimo {format_cop(rule.min_purchase_cop or 0)} para ganar un sello.",
                )
            s_pin = st.text_input("Confirma con tu PIN", type="password", key="stamp_pin")
            go = st.form_submit_button("Sumar sello", type="primary", width="stretch")
        if go:
            result = None
            if ctx.pins.is_blocked("staff", session_id()):
                st.error("Demasiados intentos. Espera unos minutos.")
            else:
                result = ctx.service.stamp_with_pin(
                    phone, s_pin, int(amount) if amount is not None else None, staff_label
                )
                if result.reason and result.reason.value == "PIN_INVALIDO":
                    ctx.pins.record_failure("staff", session_id())
            if result is not None and result.ok:
                ctx.pins.reset("staff", session_id())
                done = result.progress
                st.markdown(
                    blocks.result_html(
                        "¡Sello sumado!",
                        f"{done.customer.first_name}: {done.filled} de {done.stamps_required} sellos",
                    ),
                    unsafe_allow_html=True,
                )
                st.caption(result.receipt)
                if done.reward_available:
                    st.balloons()
                    st.markdown(
                        blocks.reward_banner_html(
                            rule.reward_description, "Ya puede canjearlo en la pestaña Premio."
                        ),
                        unsafe_allow_html=True,
                    )
            elif result is not None:
                st.markdown(
                    blocks.result_html("No se pudo sumar", result.message, ok=False),
                    unsafe_allow_html=True,
                )
        with st.expander("➕ Registrar cliente nuevo"):
            with st.form("new_customer_form"):
                name = st.text_input("Nombre", max_chars=80)
                new_phone = st.text_input("Celular", max_chars=20)
                consent = st.checkbox(
                    "El cliente autoriza el tratamiento de sus datos (Ley 1581 de 2012)"
                )
                save = st.form_submit_button("Guardar cliente", width="stretch")
            if save:
                res = ctx.service.register_customer(name, new_phone, consent)
                if res.ok:
                    st.success(
                        f"Cliente {res.customer.first_name} registrado. Ya puedes sumarle sellos."
                    )
                else:
                    st.error(res.message)

    # ------------------------------------------------------------------ 2. redeem
    with tab_redeem:
        r_phone = st.text_input(
            "Celular del cliente", placeholder="300 123 4567", key="redeem_phone", max_chars=20
        )
        r_preview = customer_preview(ctx, r_phone)
        if r_preview is not None and not r_preview.reward_available:
            st.info(f"Todavía le faltan {r_preview.remaining} sellos para el premio.")
        with st.form("redeem_form"):
            r_pin = st.text_input("Confirma con tu PIN", type="password", key="redeem_pin")
            redeem = st.form_submit_button("Entregar premio", type="primary", width="stretch")
        if redeem:
            if ctx.pins.is_blocked("staff", session_id()):
                st.error("Demasiados intentos. Espera unos minutos.")
            else:
                res = ctx.service.redeem_reward(r_phone, r_pin, staff_label)
                if res.reason and res.reason.value == "PIN_INVALIDO":
                    ctx.pins.record_failure("staff", session_id())
                if res.ok:
                    ctx.pins.reset("staff", session_id())
                    st.balloons()
                    st.markdown(
                        blocks.result_html("¡Premio entregado!", rule.reward_description),
                        unsafe_allow_html=True,
                    )
                    st.caption(res.receipt)
                else:
                    st.markdown(
                        blocks.result_html("No se pudo canjear", res.message, ok=False),
                        unsafe_allow_html=True,
                    )
        st.caption(RECEIPT_DISCLAIMER)

with side, desk_only("mostrador"):
    st.markdown(
        '<div class="sava-panel soft"><div class="sava-h">Regla activa</div>'
        f"{blocks.facts_html(rule_facts(rule))}</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sava-panel"><div class="sava-h">Dos formas de dar el sello</div>'
        '<p class="sava-note"><b>🎟️ Código:</b> genera el código y el cliente lo escribe en su '
        "celular. Es la forma más rápida.</p>"
        '<p class="sava-note"><b>✅ Sello con PIN:</b> escribe su celular y confirma con tu PIN.</p>'
        '<p class="sava-note"><b>🎁 Premio:</b> cuando complete la tarjeta, entrégalo con tu PIN.'
        "</p></div>",
        unsafe_allow_html=True,
    )

render_footer()
