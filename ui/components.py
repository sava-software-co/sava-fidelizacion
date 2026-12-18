"""Reusable widgets shared by the customer, counter and NFC pages."""

from __future__ import annotations

import html

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty.card import stamp_card_html
from sava_loyalty.clock import format_bogota
from sava_loyalty.models import Business
from sava_loyalty.money import format_cop
from sava_loyalty.phone import InvalidPhoneError, normalize_phone
from sava_loyalty.sanitize import is_http_url
from sava_loyalty.services import RECEIPT_DISCLAIMER, Progress
from ui.bootstrap import Context

CONSENT_TEXT = (
    "Autorizo a **{negocio}** a tratar mi nombre y mi número de celular para administrar "
    "mi tarjeta de fidelización, conforme a la Ley 1581 de 2012. Puedo consultar, corregir "
    "o pedir la eliminación de mis datos cuando quiera."
)
CUSTOMER_STEPS = ("Escribe tu celular", "Mira tus sellos", "Gana tu premio")


def _reraise_unless_not_found(exc: LookupError) -> None:
    """Match CustomerNotFoundError by name, not identity: after a redeploy Streamlit may hold
    a service built from an older copy of the module, whose class is a different object."""
    if type(exc).__name__ != "CustomerNotFoundError":
        raise exc


def render_progress(progress: Progress, business: Business) -> None:
    """The customer's card, reward state and the one next thing they should do."""
    reward = progress.rule.reward_description
    st.markdown(
        stamp_card_html(
            progress.filled,
            progress.stamps_required,
            business.primary_color,
            reward,
            title=business.name,
            holder=progress.customer.first_name,
        ),
        unsafe_allow_html=True,
    )
    if progress.reward_available:
        st.markdown(blocks.reward_banner_html(reward), unsafe_allow_html=True)
    else:
        n = progress.remaining
        st.markdown(
            f'<div class="sava-panel"><div class="sava-h">Hola, '
            f"{html.escape(progress.customer.first_name)} 👋</div>"
            f"Llevas <b>{progress.valid_stamps} de {progress.stamps_required}</b> sellos. "
            f"{'Te falta' if n == 1 else 'Te faltan'} <b>{n}</b> para tu premio.</div>",
            unsafe_allow_html=True,
        )
    notes = []
    if progress.rule.rule_type == "purchase" and progress.rule.min_purchase_cop:
        notes.append(
            f"Cada compra de {format_cop(progress.rule.min_purchase_cop)} o más suma un sello."
        )
    if progress.next_expiry is not None:
        notes.append(f"Tu sello más antiguo vence el {format_bogota(progress.next_expiry)}")
    notes.append(RECEIPT_DISCLAIMER)
    st.markdown(
        "".join(f'<p class="sava-note">{html.escape(n)}</p>' for n in notes),
        unsafe_allow_html=True,
    )


def rule_facts(rule) -> list[tuple[str, str]]:
    """What a customer (or the staff) needs to know about the active rule, as label/value pairs."""
    facts = [
        ("Premio", rule.reward_description),
        ("Sellos para el premio", str(rule.stamps_required)),
    ]
    if rule.rule_type == "purchase" and rule.min_purchase_cop:
        facts.append(("Compra mínima por sello", format_cop(rule.min_purchase_cop)))
    else:
        facts.append(("Cómo se gana", "Un sello por visita"))
    facts.append(
        ("Vigencia de cada sello", f"{rule.stamp_expiry_days} días")
        if rule.stamp_expiry_days
        else ("Vigencia de cada sello", "No vencen")
    )
    return facts


def program_panel(ctx: Context, business: Business) -> None:
    """Side panel for customers: the program in four facts and how to reach the business."""
    rule = ctx.service.get_active_rule()
    if rule is not None:
        st.markdown(
            '<div class="sava-panel soft"><div class="sava-h">Tu programa de fidelización</div>'
            f"{blocks.facts_html(rule_facts(rule))}"
            '<p class="sava-note" style="margin-top:10px">Pide tu código en el mostrador cada vez '
            "que compres o te atiendan.</p></div>",
            unsafe_allow_html=True,
        )
    contact_links(business)


def contact_links(business: Business) -> None:
    if business.whatsapp:
        st.link_button(
            "Escríbenos por WhatsApp",
            f"https://wa.me/{business.whatsapp.lstrip('+')}",
            width="stretch",
        )


def consent_block(business: Business) -> bool:
    st.markdown(CONSENT_TEXT.format(negocio=business.name))
    if business.data_policy_url and is_http_url(business.data_policy_url):
        st.markdown(f"[Política de tratamiento de datos]({business.data_policy_url})")
    return st.checkbox("Acepto el tratamiento de mis datos personales", key="consent")


def phone_lookup(
    ctx: Context, business: Business, key: str, *, allow_register: bool = True
) -> None:
    """One clear path: phone -> card (or a two-field registration when the number is new)."""
    state_key = f"phone_active_{key}"
    phone = st.session_state.get(state_key)
    if not phone:
        st.markdown(blocks.steps_html(CUSTOMER_STEPS), unsafe_allow_html=True)
        with st.form(f"phone_form_{key}"):
            typed = st.text_input(
                "Tu celular",
                placeholder="300 123 4567",
                key=f"phone_{key}",
                max_chars=20,
                help="El mismo número con el que te registraron.",
            )
            go = st.form_submit_button("Ver mi tarjeta", type="primary", width="stretch")
        if not go:
            return
        try:
            normalize_phone(typed)
        except InvalidPhoneError as exc:
            st.warning(str(exc))
            return
        st.session_state[state_key] = typed
        st.rerun()
        return

    try:
        progress = ctx.service.get_progress(phone)
    except LookupError as exc:
        _reraise_unless_not_found(exc)
        _register_or_explain(ctx, business, key, state_key, phone, allow_register)
        return
    except ValueError as exc:
        st.session_state.pop(state_key, None)
        st.warning(str(exc))
        return
    render_progress(progress, business)
    if st.button("Consultar otro número", key=f"other_{key}", width="stretch"):
        st.session_state.pop(state_key, None)
        st.rerun()


def _register_or_explain(
    ctx: Context, business: Business, key: str, state_key: str, phone: str, allow_register: bool
) -> None:
    if not allow_register:
        st.info("Ese número aún no está registrado. Pide que te registren en el mostrador.")
    else:
        st.markdown(
            '<div class="sava-panel"><div class="sava-h">Aún no tienes tarjeta</div>'
            "Crearla toma 10 segundos: tu nombre y tu autorización.</div>",
            unsafe_allow_html=True,
        )
        with st.form(f"register_{key}"):
            name = st.text_input("Tu nombre", max_chars=80)
            accepted = consent_block(business)
            go = st.form_submit_button("Crear mi tarjeta", type="primary", width="stretch")
        if go:
            result = ctx.service.register_customer(name, phone, accepted)
            if result.ok:
                st.rerun()
            st.error(result.message)
    if st.button("Cambiar número", key=f"change_{key}", width="stretch"):
        st.session_state.pop(state_key, None)
        st.rerun()


def customer_preview(ctx: Context, phone: str) -> Progress | None:
    """Staff helper: show who the customer is before stamping. ``None`` when not found/invalid."""
    if not phone.strip():
        return None
    try:
        normalize_phone(phone)
    except InvalidPhoneError as exc:
        st.warning(str(exc))
        return None
    try:
        progress = ctx.service.get_progress(phone)
    except LookupError as exc:
        _reraise_unless_not_found(exc)
        st.info("Ese número no está registrado. Usa **Registrar cliente nuevo** más abajo.")
        return None
    except ValueError as exc:
        st.warning(str(exc))
        return None
    chip = "🎁 Premio listo" if progress.reward_available else ""
    st.markdown(
        blocks.person_html(
            progress.customer.name,
            f"{progress.filled} de {progress.stamps_required} sellos",
            chip,
        ),
        unsafe_allow_html=True,
    )
    return progress
