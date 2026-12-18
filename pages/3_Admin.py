"""Admin page: setup checklist, branding, rule editor, share links + QR, reports, data."""

from __future__ import annotations

import plotly.express as px
import streamlit as st
from PIL import Image, UnidentifiedImageError

import theme
from sava_loyalty import html_blocks as blocks
from sava_loyalty import insights, reports
from sava_loyalty.card import stamp_card_html
from sava_loyalty.demo import DEMO_KINDS, seed_demo
from sava_loyalty.exports import at_risk_csv, customers_csv, stamps_csv
from sava_loyalty.models import Business
from sava_loyalty.money import format_cop
from sava_loyalty.phone import mask_phone
from sava_loyalty.qr import CUSTOMER_PATH, NFC_PATH, app_base_url, page_link, qr_svg
from ui.bootstrap import ADMIN, ROOT, page_setup, render_footer, require_role, safe_page_link

ctx, business = page_setup("Administración", require_business=False, audience=ADMIN)
require_role(ctx, "admin", "Administración")
svc = ctx.service
now = ctx.clock()
rule = svc.get_active_rule() if business is not None else None

cust_df = reports.customers_df(ctx.repo.list_customers())
stamps_df = reports.stamps_df(ctx.repo.list_stamps())
red_df = reports.redemptions_df(ctx.repo.list_redemptions())

tab_home, tab_biz, tab_rule, tab_links, tab_rep, tab_data, tab_remind = st.tabs(
    ["Inicio", "Negocio", "Regla", "Enlaces", "Reportes", "Datos", "Recordatorios"]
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
    target = ROOT / "assets" / "uploads"
    target.mkdir(parents=True, exist_ok=True)
    img.save(target / "logo.png", format="PNG")
    return "assets/uploads/logo.png"


def detected_base_url() -> str:
    """Public address of this app as the browser sees it (empty when it cannot be known)."""
    try:
        return app_base_url(st.context.url) or ""
    except Exception:  # noqa: BLE001 - st.context is unavailable outside a browser session
        return ""


# ------------------------------------------------------------------ Inicio
with tab_home:
    st.markdown("**Para dejar todo listo**")
    st.markdown(
        blocks.checklist_html(
            [
                (
                    "Datos del negocio",
                    "Nombre, color y logo (pestaña Negocio).",
                    business is not None,
                ),
                (
                    "Regla de sellos",
                    "Cuántos sellos y cuál es el premio (pestaña Regla).",
                    rule is not None,
                ),
                (
                    "Comparte el enlace o el QR",
                    "Imprímelo para el mostrador (pestaña Enlaces).",
                    not cust_df.empty,
                ),
                (
                    "Primer sello",
                    "Genera un código en el Mostrador y suma un sello.",
                    not stamps_df.empty,
                ),
            ]
        ),
        unsafe_allow_html=True,
    )
    if business is not None and rule is not None:
        st.markdown(
            blocks.kpis_html(
                [
                    (str(len(cust_df)), "Clientes"),
                    (str(reports.active_customers(stamps_df, now)), "Activos (30 días)"),
                    (str(len(stamps_df)), "Sellos"),
                    (str(reports.redemptions_count(red_df)), "Premios canjeados"),
                ]
            ),
            unsafe_allow_html=True,
        )
        safe_page_link("pages/2_Mostrador.py", "Ir al Mostrador", "🧾")
        safe_page_link("pages/1_Cliente.py", "Probar como cliente", "🎟️")

# ------------------------------------------------------------------ Negocio
with tab_biz:
    b = business
    with st.form("business_form"):
        name = st.text_input("Nombre del negocio", value=b.name if b else "", max_chars=60)
        color = st.color_picker("Color principal", value=b.primary_color if b else theme.ACCENT)
        logo = st.file_uploader("Logo (PNG o JPG, máx. 2 MB)", type=["png", "jpg", "jpeg"])
        whatsapp = st.text_input("WhatsApp del negocio (opcional)", value=b.whatsapp if b else "")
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

# ------------------------------------------------------------------ Regla
with tab_rule:
    if business is None:
        st.info("Guarda primero los datos del negocio.")
    else:
        st.caption(
            f"Versión activa: {rule.version}" if rule else "Aún no hay regla. Crea la primera."
        )
        types = {
            "Por visita (ej. corte de pelo)": "visit",
            "Por compra (ej. perfumería)": "purchase",
        }
        labels = list(types)
        current = (
            labels.index(next(k for k, v in types.items() if v == rule.rule_type)) if rule else 0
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
        hours = st.number_input(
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
        carry = st.checkbox(
            "Los sellos de versiones anteriores siguen contando",
            value=rule.carry_over if rule else True,
        )
        st.markdown("**Así la verá tu cliente**")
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
        if st.button("Guardar regla (crea una nueva versión)", type="primary", width="stretch"):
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

# ------------------------------------------------------------------ Enlaces
with tab_links:
    st.markdown(
        '<div class="sava-panel"><div class="sava-h">Que tus clientes entren en un toque</div>'
        "Imprime el QR y pégalo en el mostrador, o envía el enlace por WhatsApp.</div>",
        unsafe_allow_html=True,
    )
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
        for title, path, filename in targets:
            url = page_link(base, path)
            svg = qr_svg(url)
            st.markdown(f"**{title}**")
            st.markdown(blocks.qr_html(svg, url), unsafe_allow_html=True)
            st.download_button(
                "Descargar QR (SVG)",
                svg,
                filename,
                "image/svg+xml",
                key=f"dl_{path}",
                width="stretch",
            )
        if not ctx.config.nfc_enabled:
            st.caption("El acceso NFC está desactivado (`nfc_enabled = false` en los secretos).")

# ------------------------------------------------------------------ Reportes
with tab_rep:
    st.markdown(
        blocks.kpis_html(
            [
                (str(len(cust_df)), "Clientes"),
                (str(reports.active_customers(stamps_df, now)), "Activos (30 días)"),
                (str(len(stamps_df)), "Sellos"),
                (str(reports.redemptions_count(red_df)), "Premios canjeados"),
                (f"{reports.repeat_visit_rate(stamps_df):.0%}", "Tasa de repetición"),
            ]
        ),
        unsafe_allow_html=True,
    )
    statuses = (
        insights.customer_statuses(
            ctx.repo.list_customers(),
            ctx.repo.list_stamps(),
            ctx.repo.list_redemptions(),
            rule,
            now,
        )
        if rule is not None
        else []
    )
    status_by_id = {s.customer.id: s for s in statuses}
    usual = reports.median_return_days(stamps_df)
    rate = reports.redemption_rate(red_df, insights.reward_ready_ids(statuses))
    at_risk = reports.at_risk_customers(stamps_df, cust_df, now)
    st.markdown("**Así va tu programa**")
    st.markdown(
        blocks.kpis_html(
            [
                (str(reports.new_customers(cust_df, now)), "Nuevos (30 días)"),
                (f"{usual:.0f} días" if usual is not None else "—", "Regresan cada"),
                (str(reports.redemptions_since(red_df, now)), "Canjes (30 días)"),
                (f"{rate:.0%}" if rate is not None else "—", "Tasa de canje"),
                (str(len(at_risk)), "Clientes en riesgo"),
            ]
        ),
        unsafe_allow_html=True,
    )
    st.caption(
        "Regresan cada: mediana de días entre visitas. Tasa de canje: clientes que reclamaron "
        "su premio entre los que lo alcanzaron. En riesgo: no vienen hace más de 30 días o del "
        "doble de lo que suelen tardar."
    )
    st.markdown("**Clientes en riesgo**")
    if at_risk.empty:
        st.info("Ningún cliente frecuente está en riesgo por ahora.")
    else:
        for row in at_risk.head(30).itertuples(index=False):
            info, action = st.columns([3, 1], vertical_alignment="center")
            info.markdown(
                blocks.person_html(
                    row.first_name,
                    f"{mask_phone(row.phone_e164)} · suele venir cada {row.usual_days:.0f} días",
                    f"{row.days_since} días sin venir",
                ),
                unsafe_allow_html=True,
            )
            if bool(row.data_consent) and business is not None:
                progress = status_by_id.get(row.customer_id)
                message = insights.comeback_message(
                    row.first_name,
                    business.name,
                    have=progress.count if progress else 0,
                    required=rule.stamps_required if rule else 0,
                    reward=rule.reward_description if rule else "",
                )
                action.link_button(
                    "Escribir",
                    insights.whatsapp_link(row.phone_e164, message),
                    width="stretch",
                    key=f"risk_{row.customer_id}",
                )
        if len(at_risk) > 30:
            st.caption(f"Se muestran 30 de {len(at_risk)}. Descarga la lista completa.")
        st.download_button(
            "Descargar clientes en riesgo (CSV)",
            at_risk_csv(at_risk),
            "clientes-en-riesgo.csv",
            "text/csv",
            width="stretch",
        )
    if stamps_df.empty:
        st.info("Todavía no hay sellos para graficar.")
    else:
        freq = st.radio("Agrupar por", ["Día", "Semana"], horizontal=True)
        series = reports.stamps_per_period(stamps_df, "D" if freq == "Día" else "W")
        fig = px.bar(series, x="period", y="stamps", labels={"period": "", "stamps": "Sellos"})
        fig.update_traces(marker_color=business.primary_color if business else theme.ACCENT)
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 0, "r": 0, "t": 10, "b": 0},
            height=280,
        )
        if series["stamps"].max() <= 8:
            fig.update_yaxes(dtick=1)
        st.plotly_chart(fig, width="stretch")
        st.markdown("**Mejores clientes**")
        top = reports.top_customers(stamps_df, cust_df).rename(
            columns={"name": "Cliente", "stamps": "Sellos"}
        )
        st.dataframe(top, hide_index=True, width="stretch")

# ------------------------------------------------------------------ Datos
with tab_data:
    st.markdown("**Almacenamiento**")
    if ctx.config.storage_backend == "github":
        try:
            private = ctx.repo.is_private()
        except Exception as exc:  # noqa: BLE001 - show the (token-free) reason to the admin
            st.error(f"No se pudo verificar GitHub: {exc}")
        else:
            if private:
                st.success(f"Base de datos en GitHub privado: {ctx.config.github_repo}")
            else:
                st.error(
                    "¡El repositorio de datos es PÚBLICO! Cámbialo a privado en GitHub "
                    "(Settings → Danger Zone) antes de registrar clientes."
                )
    elif ctx.config.storage_backend == "gsheets":
        email = ctx.config.gcp_service_account.get("client_email", "(sin client_email)")
        st.success("Google Sheets conectado (base de datos privada).")
        st.caption(f"La hoja debe estar compartida como Editor con: {email}")
    else:
        st.warning(
            "Excel local: sirve para pruebas. En Streamlit Cloud se borra al reiniciar; "
            "para clientes reales usa el repositorio privado de GitHub."
        )
    st.markdown("**Exportar (CSV)**")
    d1, d2 = st.columns(2)
    d1.download_button(
        "Clientes", customers_csv(cust_df), "clientes.csv", "text/csv", width="stretch"
    )
    d2.download_button(
        "Sellos", stamps_csv(stamps_df, cust_df), "sellos.csv", "text/csv", width="stretch"
    )

    if business is not None:
        st.markdown("**Historial de reglas**")
        st.dataframe(
            [
                {
                    "Versión": r.version,
                    "Sellos": r.stamps_required,
                    "Premio": r.reward_description,
                    "Mínimo": format_cop(r.min_purchase_cop) if r.min_purchase_cop else "—",
                    "Horas": r.min_hours_between_stamps,
                    "Vence (días)": r.stamp_expiry_days or "nunca",
                }
                for r in ctx.repo.list_rules()
            ],
            hide_index=True,
            width="stretch",
        )

    st.markdown("**Datos de demostración**")
    if cust_df.empty:
        st.caption(
            "Solo se pueden cargar en un sistema vacío. Reemplazan el nombre y la regla del negocio."
        )
        kind = st.selectbox(
            "Tipo",
            DEMO_KINDS,
            format_func=lambda k: {"barberia": "Barbería Demo", "perfumeria": "Perfumería Demo"}[k],
        )
        if st.button("Cargar datos demo"):
            seed_demo(ctx.repo, svc, kind, now)
            st.success("Datos demo cargados.")
            st.rerun()
    else:
        st.caption(
            "Ya hay clientes registrados; los datos demo están bloqueados para proteger tu información."
        )

# ------------------------------------------------------------------ Recordatorios
with tab_remind:
    st.markdown(
        '<div class="sava-panel"><div class="sava-h">Recordatorios por WhatsApp</div>'
        "Los mensajes se envían uno por uno desde el WhatsApp del negocio: el botón abre el chat "
        "con el texto listo y tú decides si lo envías. Solo aparecen clientes que autorizaron "
        "el tratamiento de sus datos.</div>",
        unsafe_allow_html=True,
    )
    if business is None or rule is None:
        st.info("Configura el negocio y la regla de sellos para ver recordatorios.")
    else:
        groups = insights.reminder_candidates(
            ctx.repo.list_customers(),
            ctx.repo.list_stamps(),
            ctx.repo.list_redemptions(),
            rule,
            business.name,
            now,
        )
        empty_texts = {
            insights.ReminderKind.REWARD_READY: "Nadie tiene un premio pendiente por reclamar.",
            insights.ReminderKind.EXPIRING: f"No hay sellos por vencer en los próximos {insights.DEFAULT_EXPIRY_WINDOW_DAYS} días.",
            insights.ReminderKind.ONE_AWAY: "Nadie está a un sello del premio por ahora.",
        }
        for kind, title in insights.REMINDER_TITLES.items():
            items = groups.group(kind)
            st.markdown(f"**{title} ({len(items)})**")
            if not items:
                st.caption(empty_texts[kind])
                continue
            for item in items:
                info, action = st.columns([3, 1], vertical_alignment="center")
                info.markdown(
                    blocks.person_html(
                        item.customer.first_name,
                        f"{mask_phone(item.customer.phone_e164)} · {item.reason}",
                    ),
                    unsafe_allow_html=True,
                )
                action.link_button(
                    "Escribir por WhatsApp",
                    item.link,
                    width="stretch",
                    key=f"wa_{kind}_{item.customer.id}",
                )

render_footer()
