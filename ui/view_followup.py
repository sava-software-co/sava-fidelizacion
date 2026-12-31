"""Follow-up inside Administración: one-to-one WhatsApp reminders for customers to hear from you."""

from __future__ import annotations

import html

import streamlit as st

from sava_loyalty import html_blocks as blocks
from sava_loyalty import reminders
from sava_loyalty import stamp_value as sv

PAGE_SIZE = 20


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


def render(ctx, business) -> None:
    now = ctx.clock()
    rule = ctx.service.get_active_rule()
    customers = ctx.repo.list_customers()
    stamps = ctx.repo.list_stamps()
    redemptions = ctx.repo.list_redemptions()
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
        labels = reminders.POINTS_KIND_LABELS if rule.is_points else reminders.KIND_LABELS
        unit = "puntos" if rule.is_points and not rule.is_stamp_value else "sellos"
        if rule.stamp_expiry_days is not None:
            window = st.select_slider(
                f"Avisar de {unit} que vencen en los próximos",
                options=[3, 7, 15, 30],
                value=reminders.DEFAULT_EXPIRY_WINDOW_DAYS,
                format_func=lambda d: f"{d} días",
            )
        items = reminders.build_reminders(
            customers, stamps, redemptions, rule, business.name, now, expiry_window_days=window
        )
        counts = {k: sum(r.kind is k for r in items) for k in reminders.ReminderKind}
        st.markdown(
            blocks.kpis_html([(str(counts[k]), labels[k]) for k in reminders.ReminderKind]),
            unsafe_allow_html=True,
        )
        if not items:
            st.success("Por ahora nadie necesita recordatorio. Vuelve a mirar en unos días.")
        else:
            options = ["Todos", *(labels[k] for k in reminders.ReminderKind)]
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
                detail = (
                    f"{r.phone_display} · "
                    f"{sv.format_stamps(r.valid_stamps, rule.points_per_stamp)} ({r.valid_stamps} puntos)"
                    if rule.is_stamp_value
                    else f"{r.phone_display} · {r.valid_stamps} puntos"
                    if r.is_points
                    else f"{r.phone_display} · {r.valid_stamps} de {r.stamps_required} sellos"
                )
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
