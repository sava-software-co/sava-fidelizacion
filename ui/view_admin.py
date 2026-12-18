"""Administración view: summary, customer code, business + rule + QR, customers."""

from __future__ import annotations

import streamlit as st
from PIL import Image, UnidentifiedImageError

import theme
from sava_loyalty import html_blocks as blocks
from sava_loyalty import reports
from sava_loyalty.card import stamp_card_html
from sava_loyalty.exports import all_data_zip
from sava_loyalty.models import Business
from sava_loyalty.money import format_cop
from sava_loyalty.qr import CUSTOMER_PATH, NFC_PATH, app_base_url, page_link, qr_svg
from ui.bootstrap import (
    ROOT,
    go_to_view,
    safe_page_link,
    section,
    two_pane,
)
from ui.borrado import render_customer_deletion
from ui.components import code_generator


def render(ctx, business) -> None:
    svc = ctx.service
    rule = svc.get_active_rule() if business is not None else None

    cust_df = reports.customers_df(ctx.repo.list_customers())
    stamps_df = reports.stamps_df(ctx.repo.list_stamps())
    red_df = reports.redemptions_df(ctx.repo.list_redemptions())

    tab_home, tab_code, tab_biz, tab_clients = st.tabs(
        ["Resumen", "🎟️ Código", "Negocio", "Clientes"]
    )

    def save_logo(upload) -> str:
        """Validate and re-encode the upload (strips metadata, caps size). Returns the stored path."""
        if upload.size > 2_000_000:
            raise ValueError("El logo pesa más de 2 MB.")
        try:
            img = Image.open(upload)
            img.verify()
            upload.seek(0)
            img = Image.open(upload).convert("RGBA")
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("El archivo no es una imagen válida.") from exc
        img.thumbnail((512, 512))
        folder = "assets/uploads" if ctx.tenant.is_default else f"assets/uploads/{ctx.tenant.slug}"
        target = ROOT / folder
        target.mkdir(parents=True, exist_ok=True)
        img.save(target / "logo.png", format="PNG")
        return f"{folder}/logo.png"

    def detected_base_url() -> str:
        """Public address of this app as the browser sees it (empty when it cannot be known)."""
        try:
            return app_base_url(st.context.url) or ""
        except Exception:  # noqa: BLE001 - st.context is unavailable outside a browser session
            return ""

    # ------------------------------------------------------------------ Resumen
    with tab_home:
        if business is None or rule is None:
            st.markdown(
                '<div class="sava-panel soft"><div class="sava-h">Empieza por aquí</div>'
                "En la pestaña <b>Negocio</b> guarda el nombre, el logo y la regla del premio. "
                "Después verás aquí tus clientes, sellos y premios.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                blocks.kpis_html(
                    [
                        (str(len(cust_df)), "Clientes"),
                        (str(len(stamps_df)), "Sellos"),
                        (str(reports.redemptions_count(red_df)), "Premios entregados"),
                    ]
                ),
                unsafe_allow_html=True,
            )
            link_a, link_b = st.columns(2)
            if link_a.button("🧾 Ir al Mostrador", key="admin_to_counter", width="stretch"):
                go_to_view("mostrador")
            safe_page_link("pages/5_Seguimiento.py", "A quién escribirle", "💬", container=link_b)

    # ------------------------------------------------------------------ Código para el cliente
    with tab_code:
        if business is None or rule is None:
            st.info("Primero guarda el negocio y la regla: después podrás generar códigos.")
        else:
            code_left, code_right = two_pane()
            with code_left:
                code_generator(ctx, business, "Admin", key="admin")
            with code_right:
                st.markdown(
                    '<div class="sava-panel soft"><div class="sava-h">Así lo usa el cliente</div>'
                    '<p class="sava-note">1. Abre <b>Ver mis sellos</b> y escribe su celular.</p>'
                    '<p class="sava-note">2. Escribe el código que le diste.</p>'
                    '<p class="sava-note">3. El sello aparece en su tarjeta al instante.</p></div>',
                    unsafe_allow_html=True,
                )

    # ------------------------------------------------------------------ Negocio
    with tab_biz:
        b = business
        with st.form("business_form"):
            name = st.text_input("Nombre del negocio", value=b.name if b else "", max_chars=60)
            color = st.color_picker("Color principal", value=b.primary_color if b else theme.ACCENT)
            logo = st.file_uploader("Logo (PNG o JPG, máx. 2 MB)", type=["png", "jpg", "jpeg"])
            whatsapp = st.text_input(
                "WhatsApp del negocio (opcional)", value=b.whatsapp if b else ""
            )
            payment_url = st.text_input(
                "Enlace de pago (opcional, https://...)", value=b.payment_url if b else ""
            )
            policy_url = st.text_input(
                "URL de la política de datos (opcional, https://...)",
                value=b.data_policy_url if b else "",
            )
            ttl = st.number_input(
                "Vigencia del código (minutos)", 1, 120, value=b.code_ttl_minutes if b else 10
            )
            saved = st.form_submit_button("Guardar negocio", type="primary", width="stretch")
        if saved:
            try:
                logo_path = save_logo(logo) if logo else (b.logo_path if b else "")
                new = Business(
                    id=b.id if b else "negocio",
                    name=name,
                    logo_path=logo_path,
                    primary_color=color,
                    whatsapp=whatsapp.strip(),
                    payment_url=payment_url.strip(),
                    active_rule_id=b.active_rule_id if b else "",
                    data_policy_url=policy_url.strip(),
                    code_ttl_minutes=int(ttl),
                )
                svc.save_business(new)
                st.success("Negocio guardado.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

        # ------------------------------------------------------------------ Regla (same tab)
        section("Regla del premio")
        if business is None:
            st.info("Guarda primero los datos del negocio.")
        else:
            if rule is None:
                st.caption("Aún no hay regla. Crea la primera.")
            types = {
                "Por visita (ej. corte de pelo)": "visit",
                "Por compra (ej. perfumería)": "purchase",
            }
            labels = list(types)
            current = (
                labels.index(next(k for k, v in types.items() if v == rule.rule_type))
                if rule
                else 0
            )
            rule_label = st.radio("Tipo de regla", labels, index=current, horizontal=True)
            rule_type = types[rule_label]
            required = st.number_input(
                "Sellos para el premio", 1, 50, value=rule.stamps_required if rule else 5
            )
            reward = st.text_input(
                "Premio", value=rule.reward_description if rule else "Corte gratis", max_chars=80
            )
            min_purchase = None
            if rule_type == "purchase":
                min_purchase = st.number_input(
                    "Compra mínima para ganar un sello (COP)",
                    min_value=1,
                    step=1000,
                    value=(rule.min_purchase_cop if rule and rule.min_purchase_cop else 50_000),
                )
            advanced = st.expander("Opciones avanzadas")
            hours = advanced.number_input(
                "Horas mínimas entre sellos (antiabuso; 20 = un sello por día)",
                0,
                24 * 90,
                value=rule.min_hours_between_stamps if rule else 20,
            )
            never = st.checkbox(
                "Los sellos nunca vencen", value=bool(rule) and rule.stamp_expiry_days is None
            )
            expiry = None
            if not never:
                expiry = st.number_input(
                    "Días de vigencia de cada sello",
                    1,
                    3650,
                    value=(rule.stamp_expiry_days if rule and rule.stamp_expiry_days else 120),
                )
            carry = advanced.checkbox(
                "Los sellos de versiones anteriores siguen contando",
                value=rule.carry_over if rule else True,
            )
            section("Así la verá tu cliente")
            st.markdown(
                stamp_card_html(
                    min(2, int(required)),
                    int(required),
                    business.primary_color,
                    reward or "Premio",
                    title=business.name,
                ),
                unsafe_allow_html=True,
            )
            if rule_type == "purchase":
                st.caption(f"Cada compra de {format_cop(int(min_purchase))} o más suma un sello.")
            if st.button("Guardar regla", type="primary", width="stretch"):
                fields = {
                    "rule_type": rule_type,
                    "stamps_required": int(required),
                    "reward_description": reward,
                    "min_purchase_cop": int(min_purchase) if min_purchase is not None else None,
                    "min_hours_between_stamps": int(hours),
                    "stamp_expiry_days": int(expiry) if expiry is not None else None,
                    "carry_over": carry,
                }
                try:
                    if rule is None:
                        svc.create_rule(business, **fields)
                    else:
                        svc.edit_rule(**fields)
                    st.success("Regla guardada. Los sellos anteriores no se modifican.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        # ------------------------------------------------------------------ Enlaces (same tab)
        section("Enlace y QR para tus clientes")
        st.caption("Imprime el QR y pégalo en el mostrador, o envía el enlace por WhatsApp.")
        base = app_base_url(
            st.text_input(
                "Dirección de tu app",
                value=detected_base_url(),
                placeholder="https://tu-app.streamlit.app",
                help="Se detecta sola. Si aparece vacía, pégala desde la barra del navegador.",
            )
        )
        if base is None:
            st.info("Escribe la dirección de tu app (empieza por https://) para generar el QR.")
        else:
            targets = [("Tarjeta del cliente", CUSTOMER_PATH, "qr-cliente.svg")]
            if ctx.config.nfc_enabled:
                targets.append(("Acceso NFC", NFC_PATH, "qr-nfc.svg"))
            for col, (title, path, filename) in zip(st.columns(len(targets)), targets, strict=True):
                url = page_link(base, path, "" if ctx.tenant.is_default else ctx.tenant.slug)
                svg = qr_svg(url)
                col.markdown(f'<div class="sava-section">{title}</div>', unsafe_allow_html=True)
                col.markdown(blocks.qr_html(svg, url), unsafe_allow_html=True)
                col.download_button(
                    "Descargar QR (SVG)",
                    svg,
                    filename,
                    "image/svg+xml",
                    key=f"dl_{path}",
                    width="stretch",
                )
            if not ctx.config.nfc_enabled:
                st.caption(
                    "El acceso NFC está desactivado (`nfc_enabled = false` en los secretos)."
                )

    # ------------------------------------------------------------------ Clientes
    with tab_clients:
        if ctx.config.storage_backend == "github":
            try:
                private = ctx.repo.is_private()
            except Exception:  # noqa: BLE001 - a failed check must not break the admin page
                private = True
            if not private:
                st.error(
                    "¡El repositorio de datos es PÚBLICO! Cámbialo a privado en GitHub "
                    "(Settings → Danger Zone) antes de registrar clientes."
                )
        section("Descargar tus datos")
        st.download_button(
            "Descargar todo (clientes y sellos)",
            all_data_zip(cust_df, stamps_df),
            "fidelizacion-datos.zip",
            "application/zip",
            width="stretch",
        )
        render_customer_deletion(ctx)
