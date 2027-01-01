"""Administración view: Resumen, Código, Ajustes and Clientes.

«Ajustes» is split into short sections picked at the top (only one is drawn at a time, so the
phone screen stays short): Negocio, Regla del premio, Enlace y QR, Seguridad y PIN, and
Google Wallet (Android, only in SAVA's own program). Each one opens with one plain sentence that
says what it is for, and every save ends with the small «Cambio guardado» notice.
"""

from __future__ import annotations

import dataclasses

import streamlit as st

import theme
from sava_loyalty import html_blocks as blocks
from sava_loyalty import reports, wallet
from sava_loyalty import stamp_value as sv
from sava_loyalty.card import points_card_html, stamp_card_html
from sava_loyalty.exports import all_data_zip
from sava_loyalty.models import Business
from sava_loyalty.money import format_cop
from sava_loyalty.qr import app_base_url, business_link, qr_svg
from sava_loyalty.staff_session import STAFF_SESSION_HOURS
from ui import view_followup
from ui.bootstrap import (
    go_to_view,
    logo_src,
    save_logo,
    seal_src,
    section,
    waiting_logo,
)
from ui.borrado import render_customer_deletion
from ui.components import code_generator, md_safe
from ui.feedback import flash_saved, guard_save
from ui.stay import set_tab_param, sticky_tabs
from ui.wallet_button import IPHONE_TIP, wallet_offered, wallet_section

TABS = {
    "resumen": "Resumen",
    "codigo": "🎟️ Código",
    "ajustes": "⚙️ Ajustes",
    "clientes": "Clientes",
}
FOLLOWUP_KEY = "admin_followup"  # «A quién escribirle» opens here, on this same screen
FOLLOWUP_TAB = "escribirles"
SECTIONS = {
    "negocio": "🏪 Negocio",
    "regla": "🎁 Regla del premio",
    "enlace": "🔗 Enlace y QR",
    "seguridad": "🔒 Seguridad y PIN",
    "wallet": "📱 Google Wallet",
}
SECTION_KEY = "admin_section"
SECTION_HINT = {
    "negocio": "Cómo te ven tus clientes: nombre, color, logo, WhatsApp y enlace de pago.",
    "regla": "Cómo se gana el premio. Lo que tus clientes ya ganaron no cambia.",
    "enlace": "Un solo enlace para todos. Grábalo en el chip NFC, imprime el QR o envíalo.",
    "seguridad": "Quién entra a cada pantalla y cuánto dura el código del cliente.",
    "wallet": "La tarjeta del cliente en la cartera de su celular Android.",
}


def _hint(key: str) -> None:
    st.markdown(f'<p class="sava-note">{SECTION_HINT[key]}</p>', unsafe_allow_html=True)


def _followup_open(default: bool) -> bool:
    if FOLLOWUP_KEY not in st.session_state:
        st.session_state[FOLLOWUP_KEY] = default or st.query_params.get("tab") == FOLLOWUP_TAB
    return st.session_state[FOLLOWUP_KEY]


def _set_followup(value: bool) -> None:
    st.session_state[FOLLOWUP_KEY] = value


def render(ctx, business, *, followup: bool = False) -> None:
    if _followup_open(followup) and business is not None:
        set_tab_param(FOLLOWUP_TAB)
        st.button(
            "← Volver a Administración",
            key="followup_back",
            width="stretch",
            on_click=_set_followup,
            args=(False,),
        )
        view_followup.render(ctx, business)
        return
    svc = ctx.service
    rule = svc.get_active_rule() if business is not None else None

    tab_home, tab_code, tab_settings, tab_clients = sticky_tabs("admin", TABS)

    # ------------------------------------------------------------------ Resumen
    with tab_home:
        if business is None or rule is None:
            st.markdown(
                blocks.checklist_html(
                    [
                        (
                            "Datos del negocio",
                            "Ajustes → Negocio: nombre, color y logo.",
                            business is not None,
                        ),
                        ("Regla del premio", "Ajustes → Regla del premio.", rule is not None),
                        (
                            "Enlace y QR",
                            "Ajustes → Enlace y QR: compártelo con tus clientes.",
                            False,
                        ),
                    ]
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                blocks.kpis_html(
                    [
                        (str(len(ctx.repo.list_customers())), "Clientes"),
                        (str(len(ctx.repo.list_stamps())), "Sellos"),
                        (str(len(ctx.repo.list_redemptions())), "Premios entregados"),
                    ]
                ),
                unsafe_allow_html=True,
            )
            link_a, link_b = st.columns(2)
            if link_a.button("🧾 Ir al Mostrador", key="admin_to_counter", width="stretch"):
                go_to_view("mostrador")
            link_b.button(
                "💬 A quién escribirle",
                key="admin_followup_btn",
                width="stretch",
                on_click=_set_followup,
                args=(True,),
            )

    # ------------------------------------------------------------------ Código para el cliente
    with tab_code:
        if business is None or rule is None:
            st.info(
                "Primero guarda el negocio y la regla en ⚙️ Ajustes: después podrás generar códigos."
            )
        else:
            code_generator(ctx, business, "Admin", key="admin")

    # ------------------------------------------------------------------ Ajustes
    with tab_settings, st.container(key="adminbox"):
        chosen = _section_picker(ctx, business)
        _hint(chosen)
        if chosen == "negocio":
            _business_section(ctx, business)
        elif chosen == "regla":
            _rule_section(ctx, business, rule)
        elif chosen == "enlace":
            _link_section(ctx)
        elif chosen == "seguridad":
            _security_section(ctx, business)
        else:
            _wallet_section(ctx)

    # ------------------------------------------------------------------ Clientes
    with tab_clients:
        _private_repo_warning(ctx)
        section("Descargar tus datos")
        st.download_button(
            "Descargar todo (clientes y sellos)",
            lambda: _all_data(ctx.repo),  # built only when it is asked for
            "fidelizacion-datos.zip",
            "application/zip",
            width="stretch",
            on_click="ignore",
        )
        render_customer_deletion(ctx)


def _all_data(repo) -> bytes:
    return all_data_zip(
        reports.customers_df(repo.list_customers()), reports.stamps_df(repo.list_stamps())
    )


def _section_picker(ctx, business) -> str:
    """Segmented control of the settings sections; the business comes first when missing."""
    sections = dict(SECTIONS)
    if not wallet_offered(ctx):
        del sections["wallet"]
    if business is None:
        st.session_state[SECTION_KEY] = "negocio"
    elif st.session_state.get(SECTION_KEY) not in sections:
        st.session_state[SECTION_KEY] = st.session_state.get(f"{SECTION_KEY}_last", "negocio")
    chosen = st.segmented_control(
        "Sección de ajustes",
        list(sections),
        format_func=sections.get,
        key=SECTION_KEY,
        label_visibility="collapsed",
        width="stretch",
        required=True,  # tapping the open section again keeps it
    )
    st.session_state[f"{SECTION_KEY}_last"] = chosen
    return chosen


def _detected_base_url() -> str:
    """Public address of this app as the browser sees it (empty when it cannot be known)."""
    try:
        return app_base_url(st.context.url) or ""
    except Exception:  # noqa: BLE001 - st.context is unavailable outside a browser session
        return ""


def _business_section(ctx, b: Business | None) -> None:
    with st.form("business_form"):
        name = st.text_input(
            "Nombre del negocio", value=b.name if b else ctx.tenant.name, max_chars=60
        )
        color = st.color_picker("Color principal", value=b.primary_color if b else theme.ACCENT)
        logo = st.file_uploader("Logo (PNG o JPG, máx. 2 MB)", type=["png", "jpg", "jpeg"])
        whatsapp = st.text_input(
            "WhatsApp del negocio (opcional)",
            value=b.whatsapp if b else "",
            help="Con él, tus clientes ven el botón «Escríbenos».",
        )
        payment_url = st.text_input(
            "Enlace de pago (opcional, https://...)",
            value=b.payment_url if b else "",
            help="Tu página de pago hecha por SAVA. Con ella, tus clientes ven el botón «Pagar».",
        )
        policy_url = st.text_input(
            "URL de la política de datos (opcional, https://...)",
            value=b.data_policy_url if b else "",
        )
        saved = st.form_submit_button("Guardar negocio", type="primary", width="stretch")
    if not saved:
        return
    with guard_save():
        try:
            if logo:
                logo_path = save_logo(ctx, logo.getvalue())
            else:  # a new business starts with the logo uploaded in SAVA Master, if any
                logo_path = b.logo_path if b else waiting_logo(ctx)
            new = Business(
                id=b.id if b else "negocio",
                name=name,
                logo_path=logo_path,
                primary_color=color,
                whatsapp=whatsapp.strip(),
                payment_url=payment_url.strip(),
                active_rule_id=b.active_rule_id if b else "",
                data_policy_url=policy_url.strip(),
                code_ttl_minutes=b.code_ttl_minutes if b else 10,
                style=b.style if b else "",
            )
            ctx.service.save_business(new)
        except ValueError as exc:
            st.error(str(exc))
        else:
            flash_saved("business")
            st.rerun()


def _rule_section(ctx, business, rule) -> None:
    svc = ctx.service
    if business is None:
        st.info("Guarda primero los datos del negocio.")
        return
    if rule is None:
        st.caption("Aún no hay regla. Crea la primera.")
    types = {
        "Por visita (ej. corte de pelo)": "visit",
        "Por compra (ej. perfumería)": "purchase",
        "Puntos por compra, con premios por escalas": "points",
        "Sellos según el valor de la compra": "stamp_value",
    }
    labels = list(types)
    kind = "stamp_value" if rule is not None and rule.is_stamp_value else None
    kind = kind or (rule.rule_type if rule else None)
    current = labels.index(next(k for k, v in types.items() if v == kind)) if rule else 0
    rule_label = st.radio("Tipo de regla", labels, index=current, horizontal=True)
    rule_type = types[rule_label]
    if rule_type == "stamp_value":
        fields = _stamp_value_rule_form(rule)
    elif rule_type == "points":
        fields = _points_rule_form(rule)
    else:
        fields = _stamps_rule_form(rule, rule_type)
    section("Así la verá tu cliente")
    if rule_type == "stamp_value":
        _stamp_value_preview(ctx, business, fields)
    elif rule_type == "points":
        st.markdown(
            points_card_html(
                fields["_preview_points"],
                fields["_preview_tiers"],
                business.primary_color,
                title=business.name,
                logo=logo_src(ctx, business),
            ),
            unsafe_allow_html=True,
        )
        st.caption(f"Cada {format_cop(int(fields['cop_per_point']))} de compra suma 1 punto.")
    else:
        st.markdown(
            stamp_card_html(
                min(2, int(fields["stamps_required"])),
                int(fields["stamps_required"]),
                business.primary_color,
                fields["reward_description"] or "Premio",
                title=business.name,
                logo=logo_src(ctx, business),
                seal=seal_src(ctx, business),
            ),
            unsafe_allow_html=True,
        )
        if rule_type == "purchase":
            st.caption(
                f"Cada compra de {format_cop(int(fields['min_purchase_cop']))} o más suma un sello."
            )
    if st.button("Guardar regla", type="primary", width="stretch"):
        if fields.get("_error"):
            st.error(md_safe(fields["_error"]))
            return
        fields = {k: v for k, v in fields.items() if not k.startswith("_")}
        with guard_save():
            try:
                if rule is None:
                    svc.create_rule(business, **fields)
                else:
                    svc.edit_rule(**fields)
            except ValueError as exc:
                st.error(str(exc))
            else:
                flash_saved("rule")
                st.rerun()


def _link_section(ctx) -> None:
    base = app_base_url(
        st.text_input(
            "Dirección de tu app",
            value=_detected_base_url(),
            placeholder="https://tu-app.streamlit.app",
            help="Se detecta sola. Si aparece vacía, pégala desde la barra del navegador.",
        )
    )
    if base is None:
        st.info("Escribe la dirección de tu app (empieza por https://) para generar el QR.")
        return
    url = business_link(base, "" if ctx.tenant.is_default else ctx.tenant.slug)
    svg = qr_svg(url)
    st.code(url, language=None)
    st.markdown(blocks.qr_html(svg, url), unsafe_allow_html=True)
    st.download_button(
        "Descargar QR (SVG)",
        svg,
        "qr-sava-fidelizacion.svg",
        "image/svg+xml",
        key="dl_qr",
        width="stretch",
    )


def _private_repo_warning(ctx) -> bool:
    """Red alert when the data repository is public. Returns True when it is private (or n/a)."""
    if ctx.config.storage_backend != "github":
        return True
    try:
        private = ctx.repo.is_private()
    except Exception:  # noqa: BLE001 - a failed check must not break the admin page
        private = True
    if not private:
        st.error(
            "¡El repositorio de datos es PÚBLICO! Cámbialo a privado en GitHub "
            "(Settings → Danger Zone) antes de registrar clientes."
        )
    return private


def _security_section(ctx, b: Business | None) -> None:
    st.markdown(
        blocks.facts_html(
            [
                ("Mostrador", "Entra con el PIN del mostrador (personal)"),
                ("Administración", "Entra con el PIN de administración (dueño)"),
                (
                    "La sesión se cierra sola",
                    f"A las {STAFF_SESSION_HOURS} horas de entrar (aunque recargues la página), "
                    "o al tocar «Salir»",
                ),
                ("Intentos fallidos", "Tras varios PIN errados, espera unos minutos"),
            ]
        ),
        unsafe_allow_html=True,
    )
    st.caption(
        "Los PIN no se muestran aquí ni se guardan a la vista. ¿Se perdió uno o lo sabe alguien "
        "que ya no trabaja contigo? Pídele a SAVA unos PIN nuevos."
    )
    if _private_repo_warning(ctx) and ctx.config.storage_backend == "github":
        st.markdown(
            blocks.status_html("Tus datos están en privado", "Solo tu app puede leerlos.", ok=True),
            unsafe_allow_html=True,
        )
    if b is None:
        st.info("Guarda primero los datos del negocio.")
        return
    section("Código del cliente")
    with st.form("security_form"):
        ttl = st.number_input(
            "Vigencia del código (minutos)",
            1,
            120,
            value=b.code_ttl_minutes,
            help="Cada código sirve una sola vez. Menos minutos = más seguro.",
        )
        saved = st.form_submit_button("Guardar seguridad", type="primary", width="stretch")
    if saved:
        with guard_save():
            ctx.service.save_business(dataclasses.replace(b, code_ttl_minutes=int(ttl)))
            flash_saved("security")
            st.rerun()


def _wallet_section(ctx) -> None:
    """Google Wallet (Android): is it on? If not, the owner's four steps. Never shows a value."""
    slug = "principal" if ctx.tenant.is_default else ctx.tenant.slug
    status = wallet.setup_status(wallet_section(), slug)
    title = "Google Wallet activo" if status.active else "Google Wallet todavía no está activo"
    st.markdown(blocks.status_html(title, status.summary, ok=status.active), unsafe_allow_html=True)
    if not status.active:
        if status.missing:
            st.caption("Falta en Secrets: " + ", ".join(status.missing) + ".")
        section("Lo que te toca a ti (una sola vez)")
        st.markdown(
            blocks.checklist_html([(t, h, False) for t, h in wallet.SETUP_STEPS]),
            unsafe_allow_html=True,
        )
        st.caption(
            f"Guía completa, paso a paso: {wallet.SETUP_GUIDE} en el repositorio de la app. "
            "Crear cuentas y aceptar términos de Google lo haces tú."
        )
    section("iPhone")
    st.markdown(
        f'<p class="sava-note">{IPHONE_TIP} No usamos Apple Wallet.</p>', unsafe_allow_html=True
    )


def _expiry_inputs(rule, noun: str) -> tuple[int | None, bool]:
    never = st.checkbox(
        f"Los {noun} nunca vencen", value=bool(rule) and rule.stamp_expiry_days is None
    )
    expiry = None
    if not never:
        expiry = st.number_input(
            f"Días de vigencia de los {noun}",
            1,
            3650,
            value=(rule.stamp_expiry_days if rule and rule.stamp_expiry_days else 120),
        )
    carry = st.expander("Opciones avanzadas").checkbox(
        f"Los {noun} de versiones anteriores siguen contando",
        value=rule.carry_over if rule else True,
    )
    return (int(expiry) if expiry is not None else None), carry


def _stamps_rule_form(rule, rule_type: str) -> dict:
    same = rule is not None and not rule.is_points
    required = st.number_input(
        "Sellos para el premio", 1, 50, value=rule.stamps_required if same else 5
    )
    reward = st.text_input(
        "Premio", value=rule.reward_description if same else "Corte gratis", max_chars=80
    )
    min_purchase = None
    if rule_type == "purchase":
        min_purchase = st.number_input(
            "Compra mínima para ganar un sello (COP)",
            min_value=1,
            step=1000,
            value=(rule.min_purchase_cop if rule and rule.min_purchase_cop else 50_000),
        )
    # Every new code from the counter is a new purchase and always earns its stamp,
    # so there is no waiting time to set here.
    hours = rule.min_hours_between_stamps if rule else 0
    expiry, carry = _expiry_inputs(rule, "sellos")
    return {
        "rule_type": rule_type,
        "stamps_required": int(required),
        "reward_description": reward,
        "min_purchase_cop": int(min_purchase) if min_purchase is not None else None,
        "min_hours_between_stamps": int(hours),
        "stamp_expiry_days": expiry,
        "carry_over": carry,
        "cop_per_point": None,
        "tiers": "",
        "stamp_value_cop": None,
        "max_stamps_per_purchase": None,
    }


def _points_rule_form(rule) -> dict:
    """Points per purchase: pesos per point and 2 or 3 rewards from cheapest to best."""
    same = rule is not None and rule.is_points
    st.caption(
        "Tu cliente suma puntos con cada compra y elige: un premio pequeño pronto o uno mejor si "
        "sigue juntando. Escribe de 1 a 3 premios, del más barato al más caro."
    )
    cop_per_point = st.number_input(
        "Pesos de compra por cada punto (COP)",
        min_value=1,
        max_value=1_000_000,
        step=100,
        value=int(rule.cop_per_point) if same and rule.cop_per_point else 1000,
        help="Con 1.000, una compra de $35.000 suma 35 puntos.",
    )
    current = list(rule.tier_list) if same else []
    defaults = [(50, "Café gratis"), (120, "Almuerzo gratis"), (300, "")]
    pairs: list[tuple[int, str]] = []
    for i in range(3):
        pts, reward = (current[i].points, current[i].reward) if i < len(current) else defaults[i]
        left, right = st.columns([1, 2])
        cost = left.number_input(
            f"Puntos premio {i + 1}", 1, 100_000, value=int(pts), key=f"tier_pts_{i}"
        )
        text = right.text_input(
            f"Premio {i + 1}" + (" (opcional)" if i else ""),
            value=reward,
            max_chars=80,
            key=f"tier_txt_{i}",
        )
        pairs.append((int(cost), text))
    use_min = st.checkbox(
        "Pedir una compra mínima para sumar puntos", value=same and bool(rule.min_purchase_cop)
    )
    min_purchase = None
    if use_min:
        min_purchase = st.number_input(
            "Compra mínima (COP)",
            min_value=1,
            step=1000,
            value=(rule.min_purchase_cop if same and rule.min_purchase_cop else 10_000),
        )
    expiry, carry = _expiry_inputs(rule, "puntos")
    filled = [(c, t.strip()) for c, t in pairs if t.strip()]
    tiers_text = ";".join(f"{c}|{t}" for c, t in filled)
    preview_points = round(filled[0][0] * 0.6) if filled else 0
    return {
        "rule_type": "points",
        "stamps_required": 1,
        "reward_description": filled[0][1] if filled else "",
        "min_purchase_cop": int(min_purchase) if min_purchase is not None else None,
        "min_hours_between_stamps": int(rule.min_hours_between_stamps) if rule else 0,
        "stamp_expiry_days": expiry,
        "carry_over": carry,
        "cop_per_point": int(cop_per_point),
        "tiers": tiers_text,
        "stamp_value_cop": None,
        "max_stamps_per_purchase": None,
        "_preview_points": preview_points,
        "_preview_tiers": filled or [(1, "Premio")],
    }


def _stamp_value_rule_form(rule) -> dict:
    """Stamps worth the purchase value: one stamp per X pesos, bigger purchases add a share."""
    same = rule is not None and rule.is_stamp_value
    stamps_rule = rule is not None and not rule.is_points
    st.caption(
        "Cada compra del valor de un sello suma 1 sello, y una compra mayor suma la parte que "
        "corresponde: con $40.000 por sello, una compra de $70.000 suma 1,75 sellos. Por dentro "
        "son puntos, así ningún peso se pierde para la próxima compra."
    )
    if same:
        value_default = int(rule.stamp_value_cop)
    elif rule is not None and rule.rule_type == "purchase" and rule.min_purchase_cop:
        value_default = int(rule.min_purchase_cop)
    else:
        value_default = 40_000
    stamp_value = st.number_input(
        "Valor de un sello (COP), también es la compra mínima",
        min_value=1,
        max_value=sv.MAX_STAMP_VALUE_COP,
        step=1000,
        value=value_default,
    )
    required = st.number_input(
        "Sellos para el premio",
        1,
        sv.MAX_REWARD_STAMPS,
        value=rule.reward_stamps if same else (rule.stamps_required if stamps_rule else 3),
    )
    reward = st.text_input(
        "Premio",
        value=rule.reward_description if (same or stamps_rule) else "",
        max_chars=80,
        placeholder="Ej.: producto gratis",
    )
    cop_per_point = st.number_input(
        "Pesos de compra por cada punto (COP)",
        min_value=1,
        max_value=1_000_000,
        step=100,
        value=int(rule.cop_per_point) if same and rule.cop_per_point else sv.DEFAULT_COP_PER_POINT,
        help="Con 1.000, una compra de $70.000 suma 70 puntos. Debe caber exacto en el valor "
        "del sello (40.000 ÷ 1.000 = 40 puntos por sello).",
    )
    limit = st.checkbox(
        "Poner un máximo de sellos por compra",
        value=same and rule.max_stamps_per_purchase is not None,
        help="Sin máximo, una compra grande puede completar el premio de una sola vez.",
    )
    max_stamps = None
    if limit:
        max_stamps = int(
            st.number_input(
                "Máximo de sellos por compra",
                1,
                sv.MAX_STAMPS_PER_PURCHASE,
                value=int(rule.max_stamps_per_purchase)
                if same and rule.max_stamps_per_purchase
                else max(1, int(required) - 1),
            )
        )
    expiry, carry = _expiry_inputs(rule, "sellos")
    if stamps_rule:
        st.caption(
            "Los sellos que tus clientes ya tienen siguen valiendo: cada uno cuenta como 1 sello "
            "entero, con su misma fecha de vencimiento."
        )
    try:
        fields = sv.rule_fields(
            stamp_value_cop=int(stamp_value),
            stamps_for_reward=int(required),
            reward=reward,
            cop_per_point=int(cop_per_point),
            max_stamps_per_purchase=max_stamps,
        )
        preview = sv.preview(
            stamp_value_cop=int(stamp_value),
            stamps_for_reward=int(required),
            cop_per_point=int(cop_per_point),
            max_stamps=max_stamps,
        )
    except ValueError as exc:
        return {"_error": str(exc)}
    fields.update(
        min_hours_between_stamps=int(rule.min_hours_between_stamps) if rule else 0,
        stamp_expiry_days=expiry,
        carry_over=carry,
        _preview=preview,
    )
    return fields


def _stamp_value_preview(ctx, business, fields: dict) -> None:
    """Live card and table: what 40.000 / 70.000 / 100.000 / 120.000 give."""
    if fields.get("_error"):
        st.warning(md_safe(fields["_error"]))
        return
    preview = fields["_preview"]
    pps = preview.points_per_stamp
    total = preview.reward_points // pps
    sample = min(pps * 7 // 4, preview.reward_points)  # about 1,75 stamps
    hundredths = sv.stamp_hundredths(sample, pps)
    st.markdown(
        stamp_card_html(
            hundredths // 100,
            total,
            business.primary_color,
            fields["reward_description"],
            title=business.name,
            logo=logo_src(ctx, business),
            seal=seal_src(ctx, business),
            partial=hundredths % 100,
            count=f"{sv.format_amount(hundredths)}/{total}",
            note=f"{sample} de {preview.reward_points} puntos",
        ),
        unsafe_allow_html=True,
    )
    rows = [
        (f"Compra de {format_cop(r.amount_cop)}", f"{r.points} puntos · {r.stamps}")
        for r in preview.rows
    ]
    rows.append((f"Premio ({total} sellos)", f"{preview.reward_points} puntos"))
    st.markdown(blocks.facts_html(rows), unsafe_allow_html=True)
    st.caption(f"{preview.summary} Lo que sobra de cada compra queda para la siguiente.")
