"""Mostrador view (staff): customer codes, rewards and new customers."""

from __future__ import annotations

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty import stamp_value as sv
from sava_loyalty.services import RECEIPT_DISCLAIMER
from ui.bootstrap import (
    desk_only,
    render_footer,
    session_id,
    two_pane,
)
from ui.components import code_generator, customer_preview, md_safe, rule_facts


def render(ctx, business) -> None:
    rule = ctx.service.get_active_rule()
    if rule is None:
        st.warning("Primero configura la regla en **Administración** (botón de arriba).")
        render_footer()
        st.stop()

    main, side = two_pane()
    with main:
        staff_label = st.text_input(
            "¿Quién atiende?",
            max_chars=40,
            key="staff_label",
            placeholder="Tu nombre (queda en el registro)",
        )
        tab_code, tab_redeem, tab_new = st.tabs(["🎟️ Código", "🎁 Premio", "➕ Cliente nuevo"])

        # ------------------------------------------------------------------ 1. code for the customer
        with tab_code:
            code_generator(ctx, business, staff_label, key="mostrador")

        # ------------------------------------------------------------------ 3. new customer
        with tab_new:
            with st.form("new_customer_form", clear_on_submit=True):
                name = st.text_input("Nombre", max_chars=80)
                new_phone = st.text_input("Celular", max_chars=20)
                consent = st.checkbox(
                    "El cliente autoriza el tratamiento de sus datos (Ley 1581 de 2012)"
                )
                save = st.form_submit_button("Guardar cliente", type="primary", width="stretch")
            if save:
                with st.spinner("Guardando…"):
                    res = ctx.service.register_customer(name, new_phone, consent)
                if res.ok:
                    st.success(
                        f"Cliente {res.customer.first_name} registrado. Genérale su código en Código."
                    )
                else:
                    st.error(res.message)

        # ------------------------------------------------------------------ 2. redeem
        with tab_redeem:
            r_phone = st.text_input(
                "Celular del cliente", placeholder="300 123 4567", key="redeem_phone", max_chars=20
            )
            r_preview = customer_preview(ctx, r_phone)
            tier_index = None
            if rule.is_points and r_preview is not None:
                affordable = [i for i, t in enumerate(r_preview.tiers) if t.ready]
                if not affordable and rule.is_stamp_value:
                    line = sv.status_line(rule, r_preview.points)
                    st.info(md_safe(f"Todavía no completa el premio: {line}."))
                elif not affordable:
                    nxt = r_preview.tiers[0]
                    st.info(f"Todavía le faltan {nxt.missing} puntos para {nxt.tier.reward}.")
                else:
                    tiers = rule.tier_list
                    tier_index = st.radio(
                        "¿Qué premio se lleva?",
                        affordable,
                        index=len(affordable) - 1,
                        format_func=lambda i: f"{tiers[i].reward} ({tiers[i].points} puntos)",
                        key="redeem_tier",
                    )
            elif r_preview is not None and not r_preview.reward_available:
                st.info(f"Todavía le faltan {r_preview.remaining} sellos para el premio.")
            with st.form("redeem_form"):
                r_pin = st.text_input("Confirma con tu PIN", type="password", key="redeem_pin")
                redeem = st.form_submit_button("Entregar premio", type="primary", width="stretch")
            if redeem:
                if ctx.pins.is_blocked("staff", session_id()):
                    st.error("Demasiados intentos. Espera unos minutos.")
                else:
                    with st.spinner("Guardando…"):
                        res = ctx.service.redeem_reward(
                            r_phone, r_pin, staff_label, tier=tier_index
                        )
                    if res.reason and res.reason.value == "PIN_INVALIDO":
                        ctx.pins.record_failure("staff", session_id())
                    if res.ok:
                        ctx.pins.reset("staff", session_id())
                        st.balloons()
                        delivered = res.redemption.reward_label or rule.reward_description
                        st.markdown(
                            blocks.result_html("¡Premio entregado!", delivered),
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
            '<div class="sava-panel"><div class="sava-h">Así se usa</div>'
            '<p class="sava-note"><b>🎟️ Código:</b> escribe el valor de la compra, genera el código y '
            "el cliente lo escribe en su celular. Antes de generarlo ves cuánto suma.</p>"
            '<p class="sava-note"><b>🎁 Premio:</b> cuando le alcance, elige el premio y '
            "entrégalo con tu PIN.</p>"
            '<p class="sava-note"><b>➕ Cliente nuevo:</b> regístralo tú si el cliente lo prefiere.'
            "</p></div>",
            unsafe_allow_html=True,
        )
