"""Follow-up page: one-to-one WhatsApp reminders and customer-retention reports (admin only)."""

from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st

import theme
from sava_loyalty import exports, reminders, reports, retention
from sava_loyalty import html_blocks as blocks
from sava_loyalty.phone import format_phone
from ui.bootstrap import ADMIN, page_setup, render_footer, require_role

PAGE_SIZE = 20
MUTED = "#94A3B8"

ctx, business = page_setup("Seguimiento", audience=ADMIN)
require_role(ctx, "admin", "Seguimiento")
now = ctx.clock()
rule = ctx.service.get_active_rule()
accent = theme.chrome_accent(business.primary_color if business else theme.ACCENT)

customers = ctx.repo.list_customers()
stamps = ctx.repo.list_stamps()
redemptions = ctx.repo.list_redemptions()
cust_df = reports.customers_df(customers)
stamps_df = reports.stamps_df(stamps)

tab_rem, tab_ret = st.tabs(["Recordatorios", "Clientes que vuelven"])


def _chart_layout(fig: go.Figure, height: int = 260) -> go.Figure:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        height=height,
        legend={"orientation": "h", "y": -0.2},
        bargap=0.3,
    )
    return fig


def _show_more(key: str, total: int) -> int:
    """How many cards to show; a button adds ``PAGE_SIZE`` more each time."""
    shown = st.session_state.get(key, PAGE_SIZE)
    return min(shown, total)


def _more_button(key: str, shown: int, total: int) -> None:
    if shown < total and st.button(
        f"Ver más ({total - shown} restantes)", key=f"{key}_btn", width="stretch"
    ):
        st.session_state[key] = shown + PAGE_SIZE
        st.rerun()


# ------------------------------------------------------------------ Recordatorios
with tab_rem:
    st.markdown(
        '<div class="sava-panel"><div class="sava-h">Escríbele a cada cliente en el momento justo'
        "</div>Cada botón abre tu WhatsApp con el mensaje ya escrito para esa persona. Tú lo "
        "revisas y lo envías. La lista solo muestra clientes que autorizaron el uso de sus datos."
        "</div>",
        unsafe_allow_html=True,
    )
    if rule is None:
        st.info("Crea primero la regla de sellos en Admin para ver recordatorios.")
    else:
        window = reminders.DEFAULT_EXPIRY_WINDOW_DAYS
        if rule.stamp_expiry_days is not None:
            window = st.select_slider(
                "Avisar de sellos que vencen en los próximos",
                options=[3, 7, 15, 30],
                value=reminders.DEFAULT_EXPIRY_WINDOW_DAYS,
                format_func=lambda d: f"{d} días",
            )
        items = reminders.build_reminders(
            customers, stamps, redemptions, rule, business.name, now, expiry_window_days=window
        )
        counts = {k: sum(r.kind is k for r in items) for k in reminders.ReminderKind}
        st.markdown(
            blocks.kpis_html(
                [(str(counts[k]), reminders.KIND_LABELS[k]) for k in reminders.ReminderKind]
            ),
            unsafe_allow_html=True,
        )
        if not items:
            st.success("Por ahora nadie necesita recordatorio. Vuelve a mirar en unos días.")
        else:
            options = ["Todos", *(reminders.KIND_LABELS[k] for k in reminders.ReminderKind)]
            choice = st.radio("Mostrar", options, horizontal=True, key="rem_filter")
            show_sent = st.toggle("Mostrar los que ya marqué como enviados", key="rem_show_sent")
            sent: set[str] = st.session_state.setdefault("rem_sent", set())
            visible = [
                r
                for r in items
                if (choice == "Todos" or r.label == choice)
                and (show_sent or f"{r.customer_id}:{r.kind}" not in sent)
            ]
            if not visible:
                st.info("No hay recordatorios pendientes con este filtro.")
            shown = _show_more("rem_page", len(visible))
            for r in visible[:shown]:
                key = f"{r.customer_id}:{r.kind}"
                detail = f"{r.phone_display} · {r.valid_stamps} de {r.stamps_required} sellos"
                if r.expiring_on is not None:
                    detail += f" · vencen el {reminders.spanish_date(r.expiring_on)}"
                with st.container(border=True, key=f"rem_{r.customer_id}"):
                    st.markdown(blocks.person_html(r.name, detail, r.label), unsafe_allow_html=True)
                    st.markdown(
                        f'<p class="sava-note">“{html.escape(r.message)}”</p>',
                        unsafe_allow_html=True,
                    )
                    left, right = st.columns([1, 1], vertical_alignment="center")
                    left.link_button(
                        "Abrir en WhatsApp", r.whatsapp_url, type="primary", width="stretch"
                    )
                    marked = right.checkbox("Ya lo envié", value=key in sent, key=f"sent_{key}")
                    if marked and key not in sent:
                        sent.add(key)
                        st.rerun()
                    elif not marked and key in sent:
                        sent.discard(key)
                        st.rerun()
            _more_button("rem_page", shown, len(visible))
            st.caption(
                "La marca de enviado se borra al cerrar la sesión. Mensajes uno a uno, "
                "nunca envíos masivos."
            )

# ------------------------------------------------------------------ Clientes que vuelven
with tab_ret:
    if stamps_df.empty:
        st.info("Todavía no hay sellos. Los reportes aparecen con las primeras visitas.")
    else:
        ret = retention.return_stats(stamps_df)
        red = retention.redemption_stats(customers, stamps, redemptions, rule, now)
        lapse_default = retention.suggested_lapse_days(stamps_df)
        median = ret.median_days_between_visits
        rate = red.redemption_rate
        st.markdown(
            blocks.kpis_html(
                [
                    (f"{ret.return_rate:.0%}", "Clientes que volvieron"),
                    (f"{median} días" if median is not None else "—", "Entre visitas (mediana)"),
                    (
                        str(
                            len(retention.lapsed_customers(stamps_df, cust_df, now, lapse_default))
                        ),
                        f"Sin venir hace {lapse_default}+ días",
                    ),
                    (f"{rate:.0%}" if rate is not None else "—", "Premios canjeados"),
                ]
            ),
            unsafe_allow_html=True,
        )

        st.markdown("**¿Cada cuánto vuelven?**")
        monthly = retention.monthly_visitors(stamps_df)
        fig = go.Figure(
            [
                go.Bar(
                    x=monthly["month"],
                    y=monthly["returning"],
                    name="Volvieron",
                    marker_color=accent,
                ),
                go.Bar(
                    x=monthly["month"], y=monthly["new"], name="Primera vez", marker_color=MUTED
                ),
            ]
        )
        fig.update_layout(barmode="stack")
        fig.update_xaxes(dtick="M1", tickformat="%b %Y")
        st.plotly_chart(_chart_layout(fig), width="stretch")
        buckets = retention.frequency_buckets(stamps_df)
        if buckets["customers"].sum() > 0:
            fig2 = go.Figure(
                go.Bar(
                    x=buckets["customers"],
                    y=buckets["bucket"],
                    orientation="h",
                    marker_color=accent,
                    text=buckets["customers"],
                    textposition="outside",
                )
            )
            fig2.update_yaxes(autorange="reversed")
            st.plotly_chart(_chart_layout(fig2, 220), width="stretch")
            st.caption("Clientes según su ritmo de visitas habitual (los que vinieron 2+ veces).")
        else:
            st.caption("Aún nadie ha vuelto una segunda vez.")

        st.markdown("**¿Quién dejó de venir?**")
        days = st.number_input(
            "Días sin venir",
            min_value=1,
            max_value=365,
            value=lapse_default,
            help="Sugerido: el doble del tiempo habitual entre visitas de tus clientes.",
        )
        lapsed = retention.lapsed_customers(stamps_df, cust_df, now, int(days))
        consent = {c.id: c.data_consent for c in customers}
        if lapsed.empty:
            st.success(f"Nadie lleva {int(days)} días o más sin venir.")
        else:
            st.caption(f"{len(lapsed)} clientes, primero los que más sellos tienen.")
            shown = _show_more("lapsed_page", len(lapsed))
            for row in lapsed.head(shown).itertuples(index=False):
                detail = (
                    f"{format_phone(row.phone_e164)} · hace {row.days_since} días · "
                    f"{row.stamps} {'sello' if row.stamps == 1 else 'sellos'}"
                )
                with st.container(border=True, key=f"lapsed_{row.customer_id}"):
                    st.markdown(blocks.person_html(row.name, detail), unsafe_allow_html=True)
                    if consent.get(row.customer_id):
                        text = reminders.come_back_message(
                            row.name.split(" ")[0], business.name, rule
                        )
                        st.link_button(
                            "Escribirle por WhatsApp",
                            reminders.whatsapp_link(row.phone_e164, text),
                            width="stretch",
                        )
            _more_button("lapsed_page", shown, len(lapsed))
            st.download_button(
                "Descargar la lista (CSV)",
                exports.lapsed_csv(lapsed, consent),
                file_name="clientes_que_dejaron_de_venir.csv",
                mime="text/csv",
                width="stretch",
            )

        st.markdown("**¿Cuántos canjean el premio?**")
        st.markdown(
            blocks.kpis_html(
                [
                    (str(red.rewards_redeemed), "Premios entregados"),
                    (str(red.customers_redeemed), "Clientes que canjearon"),
                    (str(red.rewards_pending), "Premios sin reclamar"),
                    (str(red.customers_pending), "Clientes con premio listo"),
                ]
            ),
            unsafe_allow_html=True,
        )
        if red.customers_pending:
            st.caption(
                "Los clientes con premio listo aparecen en Recordatorios para que les escribas."
            )
        never = retention.customers_without_stamps(cust_df, stamps_df)
        if never:
            st.caption(f"{never} clientes se registraron y todavía no tienen ningún sello.")

render_footer()
