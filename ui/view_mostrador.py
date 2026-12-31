"""Mostrador view (staff): three tabs, each one a short numbered path with big buttons.

* 🎟️ Sumar compra: 1 valor de la compra (when the rule needs it) · 2 genera el código ·
  3 díselo al cliente.
* 🎁 Entregar premio: 1 busca al cliente por celular · 2 elige el premio · 3 confirma con tu PIN.
* ➕ Cliente nuevo: 1 nombre y celular · 2 autorización · 3 guardar.

Every save shows a small «Cambio guardado» notice (``ui.feedback``) and a big result panel.
"""

from __future__ import annotations

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty import stamp_value as sv
from sava_loyalty.services import RECEIPT_DISCLAIMER
from ui.bootstrap import render_footer, session_id
from ui.components import code_generator, customer_preview, md_safe, rule_facts
from ui.feedback import flash_saved, guard_save
from ui.stay import new_op, op_token, sticky_tabs

TABS = {
    "sumar": "🎟️ Sumar compra",
    "premio": "🎁 Entregar premio",
    "nuevo": "➕ Cliente nuevo",
}


def _step(number: int, title: str, hint: str = "", *, done: bool = False) -> None:
    st.markdown(blocks.step_head_html(number, title, hint, done=done), unsafe_allow_html=True)


def render(ctx, business) -> None:
    rule = ctx.service.get_active_rule()
    if rule is None:
        st.warning("Primero configura la regla en **Administración** (botón de arriba).")
        render_footer()
        st.stop()

    with st.container(key="counter"):
        staff_label = st.text_input(
            "¿Quién atiende?",
            max_chars=40,
            key="staff_label",
            placeholder="Tu nombre (queda en el registro)",
        )
        tab_code, tab_redeem, tab_new = sticky_tabs("counter", TABS)
        with tab_code:
            _earn(ctx, business, rule, staff_label)
        with tab_redeem:
            _redeem(ctx, rule, staff_label)
        with tab_new:
            _new_customer(ctx)
        with st.expander("Regla activa"):
            st.markdown(blocks.facts_html(rule_facts(rule)), unsafe_allow_html=True)


def _earn(ctx, business, rule, staff_label: str) -> None:
    """🎟️ Sumar compra: the amount (if the rule uses it), the code, and what to tell the customer."""
    if rule.needs_amount:
        _step(1, "Escribe el valor de la compra", "Lo escribe solo el personal.")
    else:
        _step(1, "Atiende al cliente", "Cada visita o compra suma 1 sello.")
    _step(2, "Genera el código")
    code_generator(ctx, business, staff_label, key="mostrador")
    _step(3, "Díselo al cliente", "Lo escribe en «Ver mi tarjeta» y suma al instante.")


def _redeem(ctx, rule, staff_label: str) -> None:
    """🎁 Entregar premio: find the customer, pick the prize, confirm with the PIN."""
    _step(1, "Busca al cliente por su celular", "Verás su nombre y si ya le alcanza el premio.")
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
            _step(2, "Elige el premio", "Solo salen los premios que le alcanzan.")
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
    elif r_preview is not None:
        _step(2, "El premio está listo", rule.reward_description, done=True)
    _step(3, "Confirma con tu PIN y entrégalo", "El premio queda registrado en su tarjeta.")
    with st.form("redeem_form", clear_on_submit=True):
        r_pin = st.text_input("Confirma con tu PIN", type="password", key="redeem_pin")
        redeem = st.form_submit_button("Entregar premio", type="primary", width="stretch")
    delivered = st.session_state.pop("_redeem_done", None)
    if delivered is not None and not redeem:
        st.balloons()
        st.markdown(blocks.result_html("¡Premio entregado!", delivered[0]), unsafe_allow_html=True)
        st.caption(delivered[1])
    if redeem:
        if ctx.pins.is_blocked("staff", session_id()):
            st.error("Demasiados intentos. Espera unos minutos.")
        else:
            res = None
            with guard_save(), st.spinner("Guardando…"):
                res = ctx.service.once(
                    f"redeem:{op_token('redeem')}",
                    lambda: ctx.service.redeem_reward(r_phone, r_pin, staff_label, tier=tier_index),
                )
            if res is not None and res.reason and res.reason.value == "PIN_INVALIDO":
                ctx.pins.record_failure("staff", session_id())
            if res is not None and res.ok:
                ctx.pins.reset("staff", session_id())
                reward = res.redemption.reward_label or rule.reward_description
                st.session_state["_redeem_done"] = (reward, res.receipt)
                flash_saved("redeem")
                new_op("redeem")
                st.rerun()  # so the customer's balance above is already the new one
            elif res is not None:
                st.markdown(
                    blocks.result_html("No se pudo canjear", res.message, ok=False),
                    unsafe_allow_html=True,
                )
    st.caption(RECEIPT_DISCLAIMER)


def _new_customer(ctx) -> None:
    """➕ Cliente nuevo: name, phone and the customer's consent (Ley 1581)."""
    # Kept as typed when something is missing; empty again only after it is saved.
    op = op_token("new_customer")
    with st.form(f"new_customer_form_{op}"):
        _step(1, "Nombre y celular", "El celular es con el que el cliente consulta su tarjeta.")
        name = st.text_input("Nombre", max_chars=80, key=f"nc_name_{op}")
        new_phone = st.text_input("Celular", max_chars=20, key=f"nc_phone_{op}")
        _step(2, "Pide su autorización", "Pregúntale si autoriza guardar su nombre y su celular.")
        consent = st.checkbox(
            "El cliente autoriza el tratamiento de sus datos (Ley 1581 de 2012)",
            key=f"nc_consent_{op}",
        )
        _step(3, "Guarda", "Verás «Cliente guardado» cuando quede listo.")
        save = st.form_submit_button("Guardar cliente", type="primary", width="stretch")
    done = st.session_state.pop("_customer_done", None)
    if not save:
        if done:
            st.success(done)
        return
    res = None
    with guard_save(), st.spinner("Guardando…"):
        res = ctx.service.once(
            f"customer:{op}", lambda: ctx.service.register_customer(name, new_phone, consent)
        )
    if res is None:
        return
    if res.ok:
        st.session_state["_customer_done"] = (
            f"Cliente {res.customer.first_name} registrado. Genérale su código en «Sumar compra»."
        )
        flash_saved("customer")
        new_op("new_customer")
        st.rerun()
    else:
        st.markdown(
            blocks.result_html("No se pudo guardar", res.message, ok=False),
            unsafe_allow_html=True,
        )
