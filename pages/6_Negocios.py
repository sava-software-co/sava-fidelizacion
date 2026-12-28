"""SAVA's own page: give each client business its link, data file and PINs (no scripts)."""

from __future__ import annotations

import html

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty.demo import DEMO_KINDS, DEMO_LABELS, DEMO_PRESETS, seed_demo
from sava_loyalty.models import Business, new_id
from sava_loyalty.qr import app_base_url, business_link, qr_svg
from sava_loyalty.tenants import Tenant, TenantError, created_label, suggest_slug
from sava_loyalty.write_meter import LIMIT_AT, WARN_AT
from ui.bootstrap import context_for, master_setup, render_footer, require_master, section
from ui.feedback import flash_saved, guard_save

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


def show_links(tenant: Tenant) -> None:
    """The business's one link and QR: write it on its NFC tag or print it."""
    if not BASE:
        st.info("Escribe la dirección de la app para ver el enlace.")
        return
    url = business_link(BASE, "" if tenant.is_default else tenant.slug)
    st.caption(
        "Un solo enlace para el chip NFC y el QR. Abre la app con los botones Cliente, "
        "Mostrador y Administración arriba; Mostrador y Administración piden su PIN."
    )
    st.code(url, language=None)
    st.markdown(blocks.qr_html(qr_svg(url), url), unsafe_allow_html=True)
    st.download_button(
        "Descargar QR",
        qr_svg(url),
        f"qr-{tenant.slug}.svg",
        "image/svg+xml",
        key=f"dl_{tenant.slug}",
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
        section("Enlace para el chip NFC")
        show_links(tenant)
    if st.button("Ya los anoté", type="primary", width="stretch"):
        del st.session_state[NEW_PINS]
        st.rerun()
    render_footer()
    st.stop()


# ------------------------------------------------------------------ create
def create_business(
    name: str, slug: str, demo_kind: str | None, staff_pin: str, admin_pin: str
) -> None:
    """Create the business (with demo data if asked), show its PINs once and redraw."""
    try:
        made = directory.create(
            name,
            slug.strip() or suggest_slug(name),
            nfc_enabled=True,
            staff_pin=staff_pin.strip() or None,
            admin_pin=admin_pin.strip() or None,
        )
    except TenantError as exc:
        st.error(str(exc))
        return
    try:  # the business card, so the client's admin only has to set the rule
        ctx = context_for(made.tenant.slug)
        if demo_kind:
            seed_demo(ctx.repo, ctx.service, demo_kind, sh.clock(), business_name=made.tenant.name)
        else:
            ctx.service.save_business(Business(id=new_id("biz"), name=made.tenant.name))
    except Exception:  # noqa: BLE001 - the owner can still name it in Admin
        st.warning("El negocio quedó creado; termina sus datos en su página de Admin.")
    st.session_state[NEW_PINS] = {
        "slug": made.tenant.slug,
        "name": made.tenant.name,
        "staff": made.staff_pin,
        "admin": made.admin_pin,
    }
    flash_saved("tenant")
    st.rerun()


section("Demos listos")
st.caption(
    "Un clic crea el negocio con su enlace, sus datos de ejemplo y sus PIN. Cuando el cliente "
    "mande logo y colores, se personaliza en su página de Administración."
)
taken = {t.slug for t in directory.all()}
for demo_kind, (demo_name, demo_slug) in DEMO_PRESETS.items():
    with st.container(border=True):
        if demo_slug in taken:
            st.markdown(f"**{html.escape(demo_name)}** · ya creado · `?n={demo_slug}`")
            continue
        st.markdown(f"**{html.escape(demo_name)}** · {DEMO_LABELS[demo_kind]} · `?n={demo_slug}`")
        with st.form(f"preset_{demo_kind}", clear_on_submit=False, border=False):
            preset_a, preset_b = st.columns(2)
            preset_staff = preset_a.text_input(
                "PIN del mostrador (opcional)",
                key=f"preset_staff_{demo_kind}",
                max_chars=12,
                placeholder="Vacío = automático",
                help="Solo números, de 6 a 12 dígitos.",
            )
            preset_admin = preset_b.text_input(
                "PIN de administración (opcional)",
                key=f"preset_admin_{demo_kind}",
                max_chars=12,
                placeholder="Vacío = automático",
                help="Solo números, de 6 a 12 dígitos. Puede ser igual al del mostrador.",
            )
            if st.form_submit_button(f"Crear {demo_name}", type="primary", width="stretch"):
                create_business(demo_name, demo_slug, demo_kind, preset_staff, preset_admin)

section("Nuevo negocio")
NO_DEMO = "Sin datos de ejemplo (negocio vacío)"
DEMO_CHOICES = [NO_DEMO, *(DEMO_LABELS[k] for k in DEMO_KINDS)]
with st.form("new_business", clear_on_submit=False):
    name = st.text_input("Nombre del negocio", max_chars=60, placeholder="Barbería El Paisa")
    slug = st.text_input(
        "Enlace (opcional)",
        max_chars=32,
        placeholder="barberia-el-paisa",
        help="Va al final del enlace: ?n=barberia-el-paisa. Si lo dejas vacío, sale del nombre.",
    )
    demo_label = st.selectbox(
        "Datos de ejemplo",
        DEMO_CHOICES,
        help="Para una demo: carga la regla, el premio y 6 clientes ficticios ya listos.",
    )
    pin_a, pin_b = st.columns(2)
    staff_pin = pin_a.text_input(
        "PIN del mostrador (opcional)",
        max_chars=12,
        placeholder="Vacío = automático",
        help="Solo números, de 6 a 12 dígitos.",
    )
    admin_pin = pin_b.text_input(
        "PIN de administración (opcional)",
        max_chars=12,
        placeholder="Vacío = automático",
        help="Solo números, de 6 a 12 dígitos. Puede ser igual al del mostrador.",
    )
    create = st.form_submit_button("Crear negocio", type="primary", width="stretch")
if create:
    chosen_kind = next((k for k in DEMO_KINDS if DEMO_LABELS[k] == demo_label), None)
    create_business(name, slug, chosen_kind, staff_pin, admin_pin)

# ------------------------------------------------------------------ capacity
section("Capacidad de GitHub (última hora)")
usage = sh.meter.stats()
if not usage:
    st.caption(
        "Sin escrituras en la última hora. El contador empieza de cero cada vez que la app se reinicia."
    )
for stat in usage:
    with st.container(border=True):
        st.metric(stat.repo, f"{stat.total} guardados", border=False)
        st.caption(
            "Por archivo: "
            + ", ".join(f"{path} · {n}" for path, n in list(stat.by_path.items())[:6])
        )
        if stat.level == "limit":
            st.error(
                f"Pasó de {LIMIT_AT} guardados por hora en este repositorio. Mueve un negocio a su "
                "propio repositorio de datos o sube el tiempo mínimo entre guardados."
            )
        elif stat.level == "warn":
            st.warning(
                f"Ya van más de {WARN_AT} guardados por hora. GitHub frena cerca de 500: "
                "conviene repartir los negocios antes de llegar."
            )
st.caption(
    f"Aviso desde {WARN_AT} y tope recomendado de {LIMIT_AT} por repositorio y por hora. "
    "Solo cuenta lo que guarda esta app."
)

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
        with st.expander("Enlace y QR para el chip NFC"):
            show_links(tenant)
        if tenant.is_default:
            continue
        c1, c2 = st.columns(2)
        if c1.button("Nuevos PIN", key=f"pins_{tenant.slug}", width="stretch"):
            st.session_state[f"confirm_pins_{tenant.slug}"] = True
        if st.session_state.get(f"confirm_pins_{tenant.slug}"):
            st.info("Los PIN actuales dejarán de funcionar. Deja vacío lo que quieras automático.")
            new_a, new_b = st.columns(2)
            new_staff = new_a.text_input(
                "Nuevo PIN del mostrador", key=f"new_staff_{tenant.slug}", max_chars=12
            )
            new_admin = new_b.text_input(
                "Nuevo PIN de administración", key=f"new_admin_{tenant.slug}", max_chars=12
            )
            if st.button("Sí, crear nuevos PIN", key=f"pins_ok_{tenant.slug}", type="primary"):
                try:
                    made = directory.reset_pins(
                        tenant.slug,
                        staff_pin=new_staff.strip() or None,
                        admin_pin=new_admin.strip() or None,
                    )
                except TenantError as exc:
                    st.error(str(exc))
                else:
                    st.session_state.pop(f"confirm_pins_{tenant.slug}", None)
                    st.session_state[NEW_PINS] = {
                        "slug": tenant.slug,
                        "name": tenant.name,
                        "staff": made.staff_pin,
                        "admin": made.admin_pin,
                    }
                    flash_saved()
                    st.rerun()
        label = "Pausar" if tenant.active else "Activar"
        if c2.button(label, key=f"active_{tenant.slug}", width="stretch"):
            with guard_save():
                directory.set_active(tenant.slug, not tenant.active)
                flash_saved()
                st.rerun()
render_footer()
