"""Reusable widgets shared by the customer, counter and NFC pages."""

from __future__ import annotations

import html

import streamlit as st

from sava_loyalty import guide
from sava_loyalty import html_blocks as blocks
from sava_loyalty import stamp_value as sv
from sava_loyalty.card import (
    bottle_card_html,
    bottle_intro_html,
    points_card_html,
    stamp_card_html,
)
from sava_loyalty.clock import format_bogota
from sava_loyalty.models import STYLE_BOTTLE, Business
from sava_loyalty.money import format_cop
from sava_loyalty.phone import InvalidPhoneError, normalize_phone
from sava_loyalty.sanitize import is_http_url, mask_name
from sava_loyalty.services import RECEIPT_DISCLAIMER, Progress
from ui.bootstrap import (
    Context,
    forget_card,
    logo_src,
    remember_card,
    restore_card,
    seal_src,
    session_id,
)
from ui.feedback import flash_saved, guard_save, notify_saved
from ui.stay import new_op, op_token

CONSENT_TEXT = (
    "Autorizo a **{negocio}** a tratar mi nombre y mi número de celular para administrar "
    "mi tarjeta de fidelización, conforme a la Ley 1581 de 2012. Puedo consultar, corregir "
    "o pedir la eliminación de mis datos cuando quiera."
)
MAX_AMOUNT_COP = 100_000_000  # sanity cap for a single purchase typed by staff
ACTIVE_PHONE = "customer_phone"  # shared by Inicio, Cliente and NFC: the card stays open
JUST_STAMPED = "customer_just_stamped"


def md_safe(text: str) -> str:
    """Plain text for st.info/st.error: two "$" in one line would render as math (LaTeX)."""
    return text.replace("$", "\\$")


def _reraise_unless_not_found(exc: LookupError) -> None:
    """Match CustomerNotFoundError by name, not identity: after a redeploy Streamlit may hold
    a service built from an older copy of the module, whose class is a different object."""
    if type(exc).__name__ != "CustomerNotFoundError":
        raise exc


def _stamp_card(business: Business, filled: int, total: int, reward: str, **extras) -> str:
    """The stamp card in the look of the business."""
    if business.style == STYLE_BOTTLE:
        return bottle_card_html(filled, total, reward, **extras)
    return stamp_card_html(
        filled, total, business.primary_color, reward, title=business.name, **extras
    )


def render_progress(
    progress: Progress,
    business: Business,
    *,
    new_index: int | None = None,
    logo: str | None = None,
    seal: str | None = None,
) -> None:
    """The customer's card, reward state and the one next thing they should do."""
    if progress.is_stamp_value:
        _render_stamp_value(progress, business, logo=logo, seal=seal, just_added=new_index)
        return
    if progress.is_points:
        _render_points(progress, business, logo=logo, just_added=new_index)
        return
    reward = progress.rule.reward_description
    if new_index is not None:
        st.markdown(
            f'<div class="sava-win">¡Sello #{new_index + 1} sumado! 🎉'
            f"<small>{_remaining_text(progress)}</small></div>",
            unsafe_allow_html=True,
        )
    st.markdown(
        _stamp_card(
            business,
            progress.filled,
            progress.stamps_required,
            reward,
            holder=mask_name(progress.customer.first_name),
            new_index=new_index,
            logo=logo,
            seal=seal,
        ),
        unsafe_allow_html=True,
    )
    if progress.reward_available:
        st.markdown(blocks.reward_banner_html(reward), unsafe_allow_html=True)
    else:
        _render_nudge(progress)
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


def _render_points(
    progress: Progress, business: Business, *, logo: str | None, just_added: int | None
) -> None:
    """Points card: balance plus one bar per reward, and what to do next."""
    if just_added:
        st.markdown(
            f'<div class="sava-win">¡Sumaste {int(just_added)} puntos! 🎉'
            f"<small>{_remaining_text(progress)}</small></div>",
            unsafe_allow_html=True,
        )
    st.markdown(
        points_card_html(
            progress.points,
            [(t.tier.points, t.tier.reward) for t in progress.tiers],
            business.primary_color,
            title=business.name,
            holder=mask_name(progress.customer.first_name),
            logo=logo,
        ),
        unsafe_allow_html=True,
    )
    ready = [t.tier.reward for t in progress.tiers if t.ready]
    if ready:
        st.markdown(
            blocks.reward_banner_html(
                ready[-1], "Pídelo en el mostrador o sigue juntando para uno mejor."
            ),
            unsafe_allow_html=True,
        )
    if not guide.next_reward(progress).ready:
        _render_nudge(progress)
    rule = progress.rule
    notes = [f"Cada {format_cop(rule.cop_per_point or 0)} de compra suma 1 punto."]
    if rule.min_purchase_cop:
        notes.append(f"Compra mínima para sumar: {format_cop(rule.min_purchase_cop)}.")
    if progress.next_expiry is not None:
        notes.append(f"Tus puntos más antiguos vencen el {format_bogota(progress.next_expiry)}")
    notes.append(RECEIPT_DISCLAIMER)
    st.markdown(
        "".join(f'<p class="sava-note">{html.escape(n)}</p>' for n in notes),
        unsafe_allow_html=True,
    )


def _render_stamp_value(
    progress: Progress,
    business: Business,
    *,
    logo: str | None,
    seal: str | None,
    just_added: int | None,
) -> None:
    """Stamps worth the purchase value: full stamps, the partial one and the points under it."""
    rule = progress.rule
    pps = rule.points_per_stamp
    if just_added:
        st.markdown(
            f'<div class="sava-win">¡Sumaste {html.escape(sv.format_stamps(int(just_added), pps))}!'
            f" 🎉<small>{int(just_added)} puntos</small></div>",
            unsafe_allow_html=True,
        )
    hundredths = sv.stamp_hundredths(progress.points, pps)
    total = rule.reward_stamps
    st.markdown(
        _stamp_card(
            business,
            hundredths // 100,
            total,
            rule.reward_description,
            holder=mask_name(progress.customer.first_name),
            logo=logo,
            seal=seal,
            partial=hundredths % 100,
            count=f"{sv.format_amount(hundredths)}/{total}",
            note=f"{progress.points} de {rule.stamps_required} puntos",
        ),
        unsafe_allow_html=True,
    )
    if progress.reward_available:
        st.markdown(blocks.reward_banner_html(rule.reward_description), unsafe_allow_html=True)
    else:
        _render_nudge(progress)
    notes = [sv.earn_line(rule), sv.points_line(rule) + "."]
    if rule.max_stamps_per_purchase:
        notes.append(f"Máximo {rule.max_stamps_per_purchase} por compra.")
    if progress.next_expiry is not None:
        notes.append(f"Lo más antiguo de tu tarjeta vence el {format_bogota(progress.next_expiry)}")
    notes.append(RECEIPT_DISCLAIMER)
    st.markdown(
        "".join(f'<p class="sava-note">{html.escape(n)}</p>' for n in notes),
        unsafe_allow_html=True,
    )


def _render_nudge(progress: Progress) -> None:
    """The next reward in big letters, so the customer sees at once how close they are."""
    nudge = guide.next_reward(progress)
    hello = f"Hola, {mask_name(progress.customer.first_name)} 👋"
    st.markdown(
        blocks.next_reward_html(hello, nudge.headline, nudge.detail, nudge.percent),
        unsafe_allow_html=True,
    )


def _remaining_text(progress: Progress) -> str:
    if progress.is_stamp_value:
        return sv.status_line(progress.rule, progress.points)
    if progress.is_points:
        nxt = next((t for t in progress.tiers if not t.ready), None)
        if nxt is None:
            return "¡Te alcanza para cualquier premio!"
        return f"Te faltan {nxt.missing} puntos para {nxt.tier.reward}."
    if progress.reward_available:
        return "¡Completaste tu tarjeta! Ya puedes reclamar tu premio."
    n = progress.remaining
    return f"{'Te falta' if n == 1 else 'Te faltan'} {n} para tu premio."


def code_entry(ctx: Context, progress: Progress) -> None:
    """The customer types the one-time code the counter gave them and the stamp lands at once.

    Failed attempts are throttled per phone and per browser session (``AttemptLimiter``) so the
    6-digit codes cannot be guessed by brute force.
    """
    phone = progress.customer.phone_e164
    noun = "compra" if progress.is_points and not progress.is_stamp_value else "sello"
    limit_keys = (f"code:{phone}", f"code-session:{_session_key()}")
    with st.container(key="codebox"):
        st.markdown(
            f'<div class="sava-codehead"><i>🎟️</i><div><b>Suma tu {noun}</b>'
            "<span>Escribe el código de 6 dígitos que te dieron en el mostrador.</span>"
            "</div></div>",
            unsafe_allow_html=True,
        )
        op = op_token("code")
        with st.form(f"code_form_{op}", border=False):
            code = st.text_input(
                "Código de 6 dígitos",
                max_chars=7,
                placeholder="000000",
                label_visibility="collapsed",
            )
            go = st.form_submit_button(f"Sumar mi {noun}", type="primary", width="stretch")
    if not go:
        return
    if any(ctx.limiter.is_blocked(k) for k in limit_keys):
        st.error("Demasiados intentos. Espera unos minutos y vuelve a intentarlo.")
        return
    clean = "".join(ch for ch in code if ch.isdigit())
    if not clean:
        st.warning("Escribe el código de 6 dígitos que te dieron en el mostrador.")
        return
    result = None
    with guard_save(), st.spinner("Guardando…"):
        result = ctx.service.once(
            f"stamp:{op}",
            lambda: ctx.service.register_stamp(phone, clean, staff_label="Cliente"),
        )
    if result is None:  # the store failed: guard_save already said that nothing was saved
        return
    if result.ok:
        for k in limit_keys:
            ctx.limiter.reset(k)
        flash_saved("points" if result.progress.is_points else "stamp")
        st.session_state[JUST_STAMPED] = (
            result.stamp.points if result.progress.is_points else result.progress.filled - 1
        )
        if result.progress.reward_available and (
            not result.progress.is_points or result.progress.is_stamp_value
        ):
            st.session_state[JUST_STAMPED + "_reward"] = True
        new_op("code")
        st.rerun()
    if result.reason is not None and result.reason.value in {"CODIGO_INVALIDO", "CODIGO_USADO"}:
        for k in limit_keys:
            ctx.limiter.record_failure(k)
    st.markdown(
        blocks.result_html("No se pudo sumar", result.message, ok=False), unsafe_allow_html=True
    )


def code_generator(ctx: Context, business: Business, staff_label: str, *, key: str) -> None:
    """Staff side of the customer code flow: one big code with a live countdown."""
    state = f"last_code_{key}"
    rule = ctx.service.get_active_rule()
    minimum = ""
    if rule is not None and rule.is_stamp_value:
        value = html.escape(format_cop(rule.stamp_value_cop or 0))
        minimum = f" Cada <b>{value}</b> es 1 sello; lo que pase suma su parte."
    elif rule is not None and rule.is_points:
        value = html.escape(format_cop(rule.cop_per_point or 0))
        minimum = f" Cada <b>{value}</b> suma 1 punto."
    elif rule is not None and rule.rule_type == "purchase":
        value = html.escape(format_cop(rule.min_purchase_cop or 0))
        minimum = f" Solo sale si la compra es de <b>{value}</b> o más."
    st.markdown(
        f'<p class="sava-note">El código dura {int(business.code_ttl_minutes)} minutos y sirve '
        f"una sola vez.{minimum}</p>",
        unsafe_allow_html=True,
    )
    amount = None
    if rule is not None and rule.needs_amount:
        floor = (
            max(rule.min_purchase_cop or 0, rule.cop_per_point or 0)
            if rule.is_points
            else rule.min_purchase_cop or 0
        )
        amount = st.number_input(
            "Valor de la compra (COP)",
            min_value=0,
            max_value=MAX_AMOUNT_COP,
            value=None,
            step=1000,
            placeholder=f"Desde {format_cop(floor)}",
            key=f"amount_{key}",
            help="Lo escribe solo el personal. El cliente nunca digita el valor.",
        )
        if rule.is_stamp_value and amount is not None:
            st.info(md_safe(sv.purchase_text(rule, int(amount))))
    if st.button("Generar código", type="primary", width="stretch", key=f"gen_{key}"):
        made = None
        try:
            with guard_save(), st.spinner("Guardando…"):
                made = ctx.service.once(
                    f"code:{op_token(f'gen_{key}')}",
                    lambda: ctx.service.generate_auth_code(
                        staff_label, int(amount) if amount is not None else None
                    ),
                )
        except ValueError as exc:
            st.session_state.pop(state, None)
            st.error(md_safe(str(exc)))
        if made is not None:
            plain, auth = made
            notify_saved("code")
            st.session_state[state] = {
                "id": auth.id,
                "plain": plain,
                "expires_at": auth.expires_at,
                "total": int(business.code_ttl_minutes) * 60,
                "amount": auth.amount_cop,
            }
            new_op(f"gen_{key}")

    shown = st.session_state.get(state)
    points = rule is not None and rule.is_points
    if shown and shown.get("used"):
        _code_used(points)
    elif shown:
        _live_code(ctx, state, points)


def _code_used(points: bool) -> None:
    unit = "los puntos ya quedaron" if points else "el sello ya quedó"
    st.success(f"Código usado: {unit} en la tarjeta del cliente.")


@st.fragment(run_every="4s")
def _live_code(ctx: Context, state: str, points: bool = False) -> None:
    """The code on screen. Every few seconds only this box checks the code (from memory, no
    download): once the customer uses it, it disappears and can't be read off the screen again.
    The countdown bar itself drains in the browser."""
    shown = st.session_state.get(state)
    if not shown:
        return
    if shown.get("used"):
        _code_used(points)
        return
    left = int((shown["expires_at"] - ctx.clock()).total_seconds())
    if left <= 0:
        st.session_state.pop(state, None)
        st.warning("El código venció. Genera uno nuevo.")
        return
    if shown.get("id") and not ctx.service.code_is_open(shown["id"]):
        # Only this box changes: redrawing the whole page would interrupt who is typing.
        st.session_state[state] = {"used": True}
        _code_used(points)
        return
    hour = format_bogota(shown["expires_at"]).split(" ", 1)[1]
    st.markdown(
        blocks.code_html(shown["plain"], left, shown["total"], hour), unsafe_allow_html=True
    )
    if shown.get("amount") is not None:
        st.caption(f"Compra registrada en este código: {format_cop(int(shown['amount']))}")


def _session_key() -> str:
    return session_id()


def rule_facts(rule) -> list[tuple[str, str]]:
    """What a customer (or the staff) needs to know about the active rule, as label/value pairs."""
    if rule.is_stamp_value:
        facts = [
            ("Cómo se gana", f"1 sello por cada {format_cop(rule.stamp_value_cop or 0)}"),
            ("Puntos", sv.points_line(rule)),
            ("Premio", rule.reward_description),
            ("Sellos para el premio", f"{rule.reward_stamps} ({rule.stamps_required} puntos)"),
        ]
        if rule.max_stamps_per_purchase:
            facts.append(("Máximo por compra", f"{rule.max_stamps_per_purchase} sellos"))
        facts.append(
            ("Vigencia", f"{rule.stamp_expiry_days} días")
            if rule.stamp_expiry_days
            else ("Vigencia", "No vencen")
        )
        return facts
    if rule.is_points:
        facts = [("Cómo se gana", f"1 punto por cada {format_cop(rule.cop_per_point or 0)}")]
        facts += [(f"Premio de {t.points} puntos", t.reward) for t in rule.tier_list]
        if rule.min_purchase_cop:
            facts.append(("Compra mínima", format_cop(rule.min_purchase_cop)))
        facts.append(
            ("Vigencia de los puntos", f"{rule.stamp_expiry_days} días")
            if rule.stamp_expiry_days
            else ("Vigencia de los puntos", "No vencen")
        )
        return facts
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


def consent_block(business: Business) -> bool:
    st.markdown(CONSENT_TEXT.format(negocio=business.name))
    if business.data_policy_url and is_http_url(business.data_policy_url):
        st.markdown(f"[Política de tratamiento de datos]({business.data_policy_url})")
    return st.checkbox("Acepto el tratamiento de mis datos personales", key="consent")


def _card_intro(ctx: Context, business: Business) -> None:
    """Looks with their own card show it before the customer types the phone."""
    if business.style != STYLE_BOTTLE:
        return
    line = guide.bottle_line(ctx.service.get_active_rule())
    if line:
        st.markdown(bottle_intro_html(line, logo_src(ctx, business)), unsafe_allow_html=True)


def phone_lookup(
    ctx: Context, business: Business, key: str, *, allow_register: bool = True
) -> Progress | None:
    """One clear path: phone -> card + code entry (or a two-field registration when new).

    Returns the progress of the open card, or ``None`` while no card is open.
    """
    state_key = ACTIVE_PHONE
    phone = st.session_state.get(state_key)
    if not phone:
        phone = restore_card(ctx)  # the page was reloaded with a card open
        if phone:
            st.session_state[state_key] = phone
    if not phone:
        _card_intro(ctx, business)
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
            return None
        sid = session_id()
        if ctx.lookups.is_blocked("lookup", sid):
            st.error("Demasiadas consultas seguidas. Espera unos minutos y vuelve a intentarlo.")
            return None
        try:
            normalize_phone(typed)
        except InvalidPhoneError as exc:
            st.warning(str(exc))
            return None
        ctx.lookups.record_failure("lookup", sid)  # every lookup counts, found or not
        st.session_state[state_key] = typed
        remember_card(ctx, typed)
        st.rerun()
        return None

    try:
        progress = ctx.service.get_progress(phone)
    except LookupError as exc:
        _reraise_unless_not_found(exc)
        _register_or_explain(ctx, business, key, state_key, phone, allow_register)
        return None
    except ValueError as exc:
        st.session_state.pop(state_key, None)
        st.warning(str(exc))
        return None
    new_index = st.session_state.pop(JUST_STAMPED, None)
    if st.session_state.pop(JUST_STAMPED + "_reward", False):
        st.balloons()
    render_progress(
        progress,
        business,
        new_index=new_index,
        logo=logo_src(ctx, business),
        seal=seal_src(ctx, business),
    )
    if progress.is_points or not progress.reward_available:
        code_entry(ctx, progress)
    from ui.wallet_button import render_wallet_options  # local import: avoids an import cycle

    render_wallet_options(ctx, business, progress)
    if st.button("Consultar otro número", key=f"other_{key}", width="stretch"):
        forget_card(ctx)
        st.session_state.pop(state_key, None)
        st.rerun()
    return progress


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
            result = None
            with guard_save(), st.spinner("Guardando…"):
                result = ctx.service.once(
                    f"customer:{op_token('register')}",
                    lambda: ctx.service.register_customer(name, phone, accepted),
                )
            if result is not None and result.ok:
                flash_saved("customer")
                new_op("register")
                st.rerun()
            if result is not None:
                st.error(result.message)
    if st.button("Cambiar número", key=f"change_{key}", width="stretch"):
        forget_card(ctx)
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
        st.info("Ese número no está registrado. Regístralo en la pestaña **➕ Cliente nuevo**.")
        return None
    except ValueError as exc:
        st.warning(str(exc))
        return None
    chip = "🎁 Premio listo" if progress.reward_available else ""
    detail = (
        sv.status_line(progress.rule, progress.points)
        if progress.is_stamp_value
        else f"{progress.points} puntos"
        if progress.is_points
        else f"{progress.filled} de {progress.stamps_required} sellos"
    )
    st.markdown(
        blocks.person_html(progress.customer.name, detail, chip),
        unsafe_allow_html=True,
    )
    return progress
