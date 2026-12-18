"""Reusable widgets shared by the customer, counter and NFC pages."""

from __future__ import annotations

import html

import streamlit as st

from sava_loyalty.card import stamp_card_html
from sava_loyalty.clock import format_bogota
from sava_loyalty.models import Business
from sava_loyalty.phone import InvalidPhoneError, normalize_phone
from sava_loyalty.sanitize import is_http_url
from sava_loyalty.services import RECEIPT_DISCLAIMER, CustomerNotFoundError, Progress
from ui.bootstrap import Context

CONSENT_TEXT = (
    "Autorizo a **{negocio}** a tratar mi nombre y mi número de celular para administrar "
    "mi tarjeta de fidelización, conforme a la Ley 1581 de 2012. Puedo consultar, corregir "
    "o pedir la eliminación de mis datos cuando quiera."
)


def render_progress(progress: Progress, business: Business) -> None:
    st.markdown(
        f"<h3>Hola, {html.escape(progress.customer.first_name)} 👋</h3>", unsafe_allow_html=True
    )
    st.markdown(
        stamp_card_html(
            progress.filled,
            progress.stamps_required,
            business.primary_color,
            progress.rule.reward_description,
        ),
        unsafe_allow_html=True,
    )
    if progress.reward_available:
        st.markdown(
            f'<div class="sava-banner">🎉 ¡Tienes tu premio: '
            f"{html.escape(progress.rule.reward_description)}! Pídelo en el mostrador.</div>",
            unsafe_allow_html=True,
        )
    else:
        n = progress.remaining
        st.write(
            f"Llevas **{progress.valid_stamps} de {progress.stamps_required}** sellos. "
            f"{'Te falta' if n == 1 else 'Te faltan'} **{n}**."
        )
    if progress.next_expiry is not None:
        st.markdown(
            f'<p class="sava-note">Tu sello más antiguo vence el '
            f"{format_bogota(progress.next_expiry)}</p>",
            unsafe_allow_html=True,
        )
    if progress.rule.rule_type == "purchase" and progress.rule.min_purchase_cop:
        from sava_loyalty.money import format_cop

        st.markdown(
            f'<p class="sava-note">Cada compra de {format_cop(progress.rule.min_purchase_cop)} '
            "o más suma un sello.</p>",
            unsafe_allow_html=True,
        )
    st.markdown(f'<p class="sava-note">{RECEIPT_DISCLAIMER}</p>', unsafe_allow_html=True)


def contact_links(business: Business) -> None:
    if business.whatsapp:
        st.link_button("Escríbenos por WhatsApp", f"https://wa.me/{business.whatsapp.lstrip('+')}")


def consent_block(business: Business) -> bool:
    st.markdown(CONSENT_TEXT.format(negocio=business.name))
    if business.data_policy_url and is_http_url(business.data_policy_url):
        st.markdown(f"[Política de tratamiento de datos]({business.data_policy_url})")
    return st.checkbox("Acepto el tratamiento de mis datos personales", key="consent")


def phone_lookup(
    ctx: Context, business: Business, key: str, *, allow_register: bool = True
) -> None:
    """Phone -> progress, or registration form when the number is new."""
    phone = st.text_input(
        "Tu celular", placeholder="300 123 4567", key=f"phone_{key}", max_chars=20
    )
    if not phone.strip():
        return
    try:
        normalize_phone(phone)
    except InvalidPhoneError as exc:
        st.warning(str(exc))
        return
    try:
        progress = ctx.service.get_progress(phone)
    except CustomerNotFoundError:
        if not allow_register:
            st.info("Ese número aún no está registrado. Pide que te registren en el mostrador.")
            return
        st.info("Aún no tienes tarjeta. Regístrate en 10 segundos:")
        with st.form(f"register_{key}"):
            name = st.text_input("Tu nombre", max_chars=80)
            accepted = consent_block(business)
            go = st.form_submit_button("Crear mi tarjeta", type="primary")
        if go:
            result = ctx.service.register_customer(name, phone, accepted)
            if result.ok:
                st.success("¡Listo! Tu tarjeta está creada.")
                st.rerun()
            else:
                st.error(result.message)
        return
    except ValueError as exc:
        st.warning(str(exc))
        return
    render_progress(progress, business)
