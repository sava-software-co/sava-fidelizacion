"""SAVA's own page: give each client business its link, data file and PINs (no scripts)."""

from __future__ import annotations

import html

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty.models import Business, new_id
from sava_loyalty.qr import app_base_url, business_links, qr_svg
from sava_loyalty.tenants import Tenant, TenantError, created_label, suggest_slug
from ui.bootstrap import context_for, master_setup, render_footer, require_master, section

NEW_PINS = "_sava_new_pins"

sh = master_setup("Negocios")
require_master(sh)
directory = sh.directory

if not directory.supports_many:
    st.info("Varios negocios requieren almacenamiento en GitHub o Excel (`storage_backend`).")
    render_footer()
    st.stop()


def detected_base_url() -> str:
    try:
        return app_base_url(st.context.url) or ""
    except Exception:  # noqa: BLE001 - st.context is unavailable outside a browser session
        return ""


BASE = detected_base_url() or (
    app_base_url(
        st.text_input(
            "Dirección de la app",
            placeholder="https://sava-fidelizacion.streamlit.app",
            help="No se detectó sola: pégala desde la barra del navegador.",
        )
    )
    or ""
)


def links_for(tenant: Tenant) -> list[tuple[str, str]]:
    if not BASE:
        return []
    nfc = sh.config.nfc_enabled if tenant.is_default else tenant.nfc_enabled
    return business_links(BASE, "" if tenant.is_default else tenant.slug, nfc_enabled=nfc)


def show_links(tenant: Tenant) -> None:
    """The three links (customers, counter, admin) with their QR, ready for NFC tags."""
    links = links_for(tenant)
    if not links:
        st.info("Escribe la dirección de la app para ver los enlaces.")
        return
    for col, (title, url) in zip(st.columns(len(links)), links, strict=True):
        svg = qr_svg(url)
        col.markdown(
            f'<div class="sava-section">{html.escape(title)}</div>', unsafe_allow_html=True
        )
        col.code(url, language=None)
        col.markdown(blocks.qr_html(svg, url), unsafe_allow_html=True)
        col.download_button(
            "Descargar QR",
            svg,
            f"qr-{tenant.slug}-{title.lower()}.svg",
            "image/svg+xml",
            key=f"dl_{tenant.slug}_{title}",
            width="stretch",
        )


# ------------------------------------------------------------------ PINs shown once
shown = st.session_state.get(NEW_PINS)
if shown:
    section(f"PIN de {shown['name']}")
    st.warning(
        "Anótalos y entrégalos al dueño del negocio. Por seguridad no se vuelven a mostrar: "
        "si se pierden, usa **Nuevos PIN**."
    )
    pin_a, pin_b = st.columns(2)
    pin_a.markdown("**PIN del mostrador** (personal)")
    pin_a.code(shown["staff"], language=None)
    pin_b.markdown("**PIN de administración** (dueño)")
    pin_b.code(shown["admin"], language=None)
    tenant = directory.get(shown["slug"])
    if tenant is not None:
        section("Enlaces para el chip NFC")
        show_links(tenant)
    if st.button("Ya los anoté", type="primary", width="stretch"):
        del st.session_state[NEW_PINS]
        st.rerun()
    render_footer()
    st.stop()

# ------------------------------------------------------------------ create
section("Nuevo negocio")
with st.form("new_business", clear_on_submit=False):
    name = st.text_input("Nombre del negocio", max_chars=60, placeholder="Barbería El Paisa")
    slug = st.text_input(
        "Enlace (opcional)",
        max_chars=32,
        placeholder="barberia-el-paisa",
        help="Va al final del enlace: ?n=barberia-el-paisa. Si lo dejas vacío, sale del nombre.",
    )
    nfc = st.checkbox("Activar acceso NFC", value=True)
    create = st.form_submit_button("Crear negocio", type="primary", width="stretch")
if create:
    try:
        made = directory.create(name, slug.strip() or suggest_slug(name), nfc_enabled=nfc)
    except TenantError as exc:
        st.error(str(exc))
    else:
        try:  # the business card, so the client's admin only has to set the rule
            ctx = context_for(made.tenant.slug)
            ctx.service.save_business(Business(id=new_id("biz"), name=made.tenant.name))
        except Exception:  # noqa: BLE001 - the owner can still name it in Admin
            st.warning("El negocio quedó creado; termina sus datos en su página de Admin.")
        st.session_state[NEW_PINS] = {
            "slug": made.tenant.slug,
            "name": made.tenant.name,
            "staff": made.staff_pin,
            "admin": made.admin_pin,
        }
        st.rerun()

# ------------------------------------------------------------------ list
section("Negocios")
for tenant in directory.all():
    with st.container(border=True):
        state = "Activo" if tenant.active else "En pausa"
        extra = "principal, PIN en los secretos" if tenant.is_default else tenant.slug
        when = created_label(tenant)
        st.markdown(
            f"**{html.escape(tenant.name if not tenant.is_default else 'SAVA Software')}** · "
            f"{html.escape(state)} · {html.escape(extra)}"
            + (f" · creado {html.escape(when)}" if when else "")
        )
        with st.expander("Enlaces y QR (cliente, mostrador, administración)"):
            show_links(tenant)
        if tenant.is_default:
            continue
        c1, c2, c3 = st.columns(3)
        if c1.button("Nuevos PIN", key=f"pins_{tenant.slug}", width="stretch"):
            st.session_state[f"confirm_pins_{tenant.slug}"] = True
        if st.session_state.get(f"confirm_pins_{tenant.slug}"):
            st.info("Los PIN actuales dejarán de funcionar.")
            if st.button("Sí, crear nuevos PIN", key=f"pins_ok_{tenant.slug}", type="primary"):
                made = directory.reset_pins(tenant.slug)
                st.session_state.pop(f"confirm_pins_{tenant.slug}", None)
                st.session_state[NEW_PINS] = {
                    "slug": tenant.slug,
                    "name": tenant.name,
                    "staff": made.staff_pin,
                    "admin": made.admin_pin,
                }
                st.rerun()
        label = "Pausar" if tenant.active else "Activar"
        if c2.button(label, key=f"active_{tenant.slug}", width="stretch"):
            directory.set_active(tenant.slug, not tenant.active)
            st.rerun()
        nfc_label = "Quitar NFC" if tenant.nfc_enabled else "Activar NFC"
        if c3.button(nfc_label, key=f"nfc_{tenant.slug}", width="stretch"):
            directory.set_nfc(tenant.slug, not tenant.nfc_enabled)
            st.rerun()
render_footer()
