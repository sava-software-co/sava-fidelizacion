"""Counter page for staff: generate one-time codes, register stamps, redeem rewards."""

from __future__ import annotations

from datetime import timedelta

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty.money import format_cop
from sava_loyalty.services import RECEIPT_DISCLAIMER
from ui.bootstrap import STAFF, desk_only, page_setup, render_footer, require_role, two_pane
from ui.components import customer_preview, rule_facts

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
    tab_code, tab_stamp, tab_redeem = st.tabs(["1 · Código", "2 · Sello", "3 · Premio"])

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
        st.markdown(
            blocks.code_html(shown["plain"], int(remaining.total_seconds()), shown["total"]),
            unsafe_allow_html=True,
        )

    with tab_code:
        st.markdown(
            '<div class="sava-panel"><div class="sava-h">Cuando el cliente ya pagó o ya lo atendiste</div>'
            f"Genera el código y díselo: tiene {business.code_ttl_minutes} minutos para usarlo. "
            "Sirve una sola vez.</div>",
            unsafe_allow_html=True,
        )
        if st.button("Generar código nuevo", type="primary", width="stretch"):
            plain, auth = ctx.service.generate_auth_code(staff_label)
            st.session_state["last_code"] = {
                "plain": plain,
                "expires_at": auth.expires_at,
                "total": business.code_ttl_minutes * 60,
            }
        code_panel()

    # ------------------------------------------------------------------ 2. register stamp
    with tab_stamp:
        phone = st.text_input(
            "Celular del cliente",
            placeholder="300 123 4567",
            max_chars=20,
            key="stamp_phone",
            help="Escríbelo y pulsa Enter: verás quién es antes de sumar el sello.",
        )
        preview = customer_preview(ctx, phone)
        with st.form("stamp_form", clear_on_submit=False):
            code = st.text_input("Código de 6 dígitos", max_chars=6, placeholder="123456")
            amount = None
            if rule.rule_type == "purchase":
                amount = st.number_input(
                    "Valor de la compra (COP)",
                    min_value=0,
                    value=0,
                    step=1000,
                    help=f"Mínimo {format_cop(rule.min_purchase_cop or 0)} para ganar un sello.",
                )
            go = st.form_submit_button("Sumar sello", type="primary", width="stretch")
        if go:
            result = ctx.service.register_stamp(
                phone, code, int(amount) if amount is not None else None, staff_label
            )
            if result.ok:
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
                            rule.reward_description, "Ya puede canjearlo en la pestaña 3 · Premio."
                        ),
                        unsafe_allow_html=True,
                    )
            else:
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

    # ------------------------------------------------------------------ 3. redeem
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
            if ctx.limiter.is_blocked("staff"):
                st.error("Demasiados intentos. Espera unos minutos.")
            else:
                res = ctx.service.redeem_reward(r_phone, r_pin, staff_label)
                if res.reason and res.reason.value == "PIN_INVALIDO":
                    ctx.limiter.record_failure("staff")
                if res.ok:
                    ctx.limiter.reset("staff")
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
        '<div class="sava-panel"><div class="sava-h">Cómo atender en 3 pasos</div>'
        '<p class="sava-note"><b>1 · Código:</b> genéralo cuando el cliente ya pagó y díselo.</p>'
        '<p class="sava-note"><b>2 · Sello:</b> escribe su celular y el código para sumar el sello.'
        "</p>"
        '<p class="sava-note"><b>3 · Premio:</b> cuando complete la tarjeta, entrégalo con tu PIN.'
        "</p></div>",
        unsafe_allow_html=True,
    )

render_footer()
