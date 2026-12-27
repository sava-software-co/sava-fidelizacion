"""Administración view: summary, customer code, business + rule + QR, customers."""

from __future__ import annotations

import streamlit as st

import theme
from sava_loyalty import html_blocks as blocks
from sava_loyalty import reports
from sava_loyalty import stamp_value as sv
from sava_loyalty.card import points_card_html, stamp_card_html
from sava_loyalty.exports import all_data_zip
from sava_loyalty.models import Business
from sava_loyalty.money import format_cop
from sava_loyalty.qr import app_base_url, business_link, qr_svg
from ui.bootstrap import (
    go_to_view,
    logo_src,
    safe_page_link,
    save_logo,
    section,
    two_pane,
)
from ui.borrado import render_customer_deletion
from ui.components import code_generator, md_safe


def render(ctx, business) -> None:
    svc = ctx.service
    rule = svc.get_active_rule() if business is not None else None

    cust_df = reports.customers_df(ctx.repo.list_customers())
    stamps_df = reports.stamps_df(ctx.repo.list_stamps())
    red_df = reports.redemptions_df(ctx.repo.list_redemptions())

    tab_home, tab_code, tab_biz, tab_clients = st.tabs(
        ["Resumen", "🎟️ Código", "Negocio", "Clientes"]
    )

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
                logo_path = save_logo(ctx, logo.getvalue()) if logo else (b.logo_path if b else "")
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
                st.caption(
                    f"Cada {format_cop(int(fields['cop_per_point']))} de compra suma 1 punto."
                )
            else:
                st.markdown(
                    stamp_card_html(
                        min(2, int(fields["stamps_required"])),
                        int(fields["stamps_required"]),
                        business.primary_color,
                        fields["reward_description"] or "Premio",
                        title=business.name,
                        logo=logo_src(ctx, business),
                    ),
                    unsafe_allow_html=True,
                )
                if rule_type == "purchase":
                    st.caption(
                        f"Cada compra de {format_cop(int(fields['min_purchase_cop']))} o más "
                        "suma un sello."
                    )
            if st.button("Guardar regla", type="primary", width="stretch"):
                if fields.get("_error"):
                    st.error(md_safe(fields["_error"]))
                    st.stop()
                fields = {k: v for k, v in fields.items() if not k.startswith("_")}
                try:
                    if rule is None:
                        svc.create_rule(business, **fields)
                    else:
                        svc.edit_rule(**fields)
                    st.success("Regla guardada. Lo que ya ganaron tus clientes no se modifica.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        # ------------------------------------------------------------------ Enlaces (same tab)
        section("Tu enlace y QR")
        st.caption(
            "Un solo enlace para todos: tus clientes, tu mostrador y tú. Grábalo en el chip NFC, "
            "imprime el QR o envíalo por WhatsApp."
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
