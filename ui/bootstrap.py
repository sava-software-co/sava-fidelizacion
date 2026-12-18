"""Streamlit glue: build the service once per process, page chrome, role gate."""

from __future__ import annotations

import contextlib
import html
from dataclasses import dataclass
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitAPIException

import theme
from sava_loyalty.auth import AttemptLimiter, SessionLimiter, session_is_valid, verify_pin
from sava_loyalty.clock import Clock, system_clock
from sava_loyalty.config import AppConfig, ConfigError
from sava_loyalty.fingerprint import source_fingerprint
from sava_loyalty.github_store import GitHubLocation, GitHubRepository, HttpGitHubClient
from sava_loyalty.models import Business
from sava_loyalty.repository import ExcelRepository, GoogleSheetsRepository, Repository
from sava_loyalty.services import LoyaltyService
from ui import brand

ROOT = Path(__file__).resolve().parent.parent

CUSTOMER = "customer"
STAFF = "staff"
ADMIN = "admin"


@dataclass(frozen=True)
class Context:
    config: AppConfig
    repo: Repository
    service: LoyaltyService
    clock: Clock
    limiter: AttemptLimiter
    pins: SessionLimiter
    lookups: SessionLimiter


def _build_repo(cfg: AppConfig) -> Repository:
    if cfg.storage_backend == "gsheets":
        return GoogleSheetsRepository.from_service_account(cfg.gcp_service_account, cfg.sheet_id)
    if cfg.storage_backend == "github":
        location = GitHubLocation(cfg.github_repo, cfg.github_path, cfg.github_branch)
        return GitHubRepository(HttpGitHubClient(cfg.github_token, location))
    path = Path(cfg.excel_path)
    return ExcelRepository(path if path.is_absolute() else ROOT / path)


@st.cache_resource(show_spinner=False, max_entries=1)
def _context_for(code_version: str) -> Context:
    """One service per code version: a redeploy builds a fresh one (see fingerprint.py)."""
    cfg = AppConfig.from_mapping(st.secrets.to_dict())
    repo = _build_repo(cfg)
    service = LoyaltyService(
        repo, system_clock, staff_pin=cfg.staff_pin, code_pepper=cfg.code_pepper
    )
    return Context(
        cfg,
        repo,
        service,
        system_clock,
        limiter=AttemptLimiter(system_clock),
        pins=SessionLimiter(system_clock),
        lookups=SessionLimiter(
            system_clock, per_session=6, session_window=600, in_total=150, total_window=3600
        ),
    )


def session_id() -> str:
    """A random id per browser session (never shown, only used to throttle attempts)."""
    if "_sava_sid" not in st.session_state:
        import secrets

        st.session_state["_sava_sid"] = secrets.token_hex(8)
    return st.session_state["_sava_sid"]


def _context() -> Context:
    return _context_for(source_fingerprint())


def load_context() -> Context:
    try:
        return _context()
    except FileNotFoundError:
        st.error(
            "Falta `.streamlit/secrets.toml`. Copia `.streamlit/secrets.example.toml` "
            "y configura los PIN (ver README)."
        )
    except ConfigError as exc:
        st.error(str(exc))
    st.stop()
    raise RuntimeError  # pragma: no cover - st.stop() raises


def page_setup(
    title: str,
    *,
    require_business: bool = True,
    audience: str = CUSTOMER,
    tagline: str = "",
    eyebrow: str = "",
) -> tuple[Context, Business | None]:
    """Common page start. Must be the first Streamlit call of every page.

    ``audience`` picks the chrome: customers get the branded hero, staff get a compact header
    with the navigation row.
    """
    business = None
    with contextlib.suppress(Exception):  # config problems are reported by load_context() below
        business = _context().service.get_business()
    st.set_page_config(
        page_title=f"{business.name} · {title}" if business else f"SAVA · {title}",
        page_icon=str(brand.ICON) if brand.ICON.is_file() else "🎟️",
        layout="wide",  # width is capped in theme.py: roomy on computers, full width on phones
        initial_sidebar_state="collapsed",
    )
    st.markdown(
        theme.css(business.primary_color if business else theme.ACCENT, hide_sidebar=True),
        unsafe_allow_html=True,
    )
    ctx = load_context()
    business = ctx.service.get_business()
    pill = {CUSTOMER: "Programa de fidelización", STAFF: "Mostrador", ADMIN: "Administración"}
    st.markdown(brand.topbar_html("Fidelización", pill.get(audience, "")), unsafe_allow_html=True)
    refresh_button(ctx)
    if audience == CUSTOMER:
        if business is not None:
            render_brand(
                business, tagline=tagline or _rule_tagline(ctx), eyebrow=eyebrow or "Fidelización"
            )
        elif require_business:
            render_brand(None, tagline="Tu tarjeta de sellos digital", eyebrow="Próximamente")
    else:
        render_staff_nav()
        if business is not None:
            render_brand(business, compact=True)
        else:
            render_brand(
                None, tagline="Configura tu programa de fidelización", eyebrow="Primer paso"
            )
    if business is None and require_business:
        st.info("El negocio aún no está configurado. Entra a **Admin** para empezar.")
        if st.button("Ir a Admin", type="primary", width="stretch"):
            st.switch_page("pages/3_Admin.py")
        render_footer()
        st.stop()
    return ctx, business


def _rule_tagline(ctx: Context) -> str:
    """ "Junta 5 sellos y gana: Corte gratis" from the active rule (empty when there is none)."""
    rule = ctx.service.get_active_rule()
    if rule is None:
        return ""
    return f"Junta {rule.stamps_required} sellos y gana: {rule.reward_description}"


def render_brand(
    business: Business | None,
    *,
    tagline: str = "",
    eyebrow: str = "",
    compact: bool = False,
) -> None:
    """Hero for customers; one-line header for staff. Without logo: the SAVA hummingbird."""
    name = business.name if business else "SAVA Fidelización"
    logo = brand.data_uri(business.logo_path) if business and business.logo_path else None
    if compact:
        avatar = (
            f'<div class="sava-avatar"><img src="{html.escape(logo)}" alt="" '
            'style="width:100%;height:100%;border-radius:50%;object-fit:cover"></div>'
            if logo
            else f'<div class="sava-avatar">{_initials(name)}</div>'
        )
        st.markdown(
            f'<div class="sava-person" style="margin:6px 0 10px">{avatar}'
            f"<div><b>{html.escape(name)}</b><span>Programa de fidelización</span></div></div>",
            unsafe_allow_html=True,
        )
        return
    st.markdown(
        brand.hero_html(name, logo, tagline, eyebrow=eyebrow, bird_fallback=True),
        unsafe_allow_html=True,
    )


def _initials(name: str) -> str:
    letters = "".join(p[0] for p in name.split()[:2]) or "S"
    return html.escape(letters.upper())


def two_pane(ratio: tuple[float, float] = (1, 1)):
    """Two equal, symmetric columns on computers; on phones Streamlit stacks them (main first)."""
    return st.columns(ratio, gap="large")


def desk_only(name: str):
    """Container shown on computers and hidden on phones (keeps the phone view short)."""
    return st.container(key=f"desk_only_{name}")


def section(title: str) -> None:
    """Section title with the SAVA blue accent bar."""
    st.markdown(f'<div class="sava-section">{html.escape(title)}</div>', unsafe_allow_html=True)


def safe_page_link(page: str, label: str, icon: str, *, container=None) -> None:
    """``st.page_link`` that skips silently when the page is not registered (page run alone)."""
    try:
        (container or st).page_link(page, label=label, icon=icon)
    except StreamlitAPIException:
        return


def render_staff_nav() -> None:
    """Top navigation for staff pages (the sidebar is hidden on every page)."""
    links = (
        ("pages/2_Mostrador.py", "Mostrador", "🧾"),
        ("pages/3_Admin.py", "Admin", "⚙️"),
        ("pages/1_Cliente.py", "Cliente", "🎟️"),
    )
    with st.container(key="staffnav"):
        for col, (page, label, icon) in zip(st.columns(3), links, strict=True):
            safe_page_link(page, label, icon, container=col)


def render_footer() -> None:
    st.markdown(brand.footer_html(), unsafe_allow_html=True)


def refresh_button(ctx: Context) -> None:
    """Small "Actualizar" pill in the top bar: re-reads the data and redraws the page."""
    with st.container(key="refreshbar"):
        if st.button("↻ Actualizar", key="refresh_btn", help="Ver los cambios más recientes"):
            invalidate = getattr(ctx.repo, "invalidate", None)
            if callable(invalidate):
                invalidate()
            st.rerun()


def require_role(ctx: Context, role: str, label: str) -> None:
    """PIN gate (constant-time check, throttled, session timeout). Stops the page if not logged in."""
    key = f"auth_{role}_at"
    expected = ctx.config.staff_pin if role == STAFF else ctx.config.admin_pin
    now = ctx.clock()
    if session_is_valid(st.session_state.get(key), now, ctx.config.session_hours):
        with st.container(key="sessionbar"):
            left, right = st.columns([1, 1], vertical_alignment="center")
        left.markdown(
            f'<span class="sava-chip">🔓 Sesión: {html.escape(label)}</span>',
            unsafe_allow_html=True,
        )
        if right.button("Salir", key=f"logout_{role}", width="stretch"):
            del st.session_state[key]
            st.rerun()
        return
    st.session_state.pop(key, None)
    st.markdown(
        '<div class="sava-panel" style="text-align:center">'
        '<div style="font-size:2rem">🔒</div>'
        f'<div class="sava-h">Acceso: {html.escape(label)}</div>'
        '<div class="sava-note">Escribe tu PIN. Si no lo tienes, pídelo a quien administra el negocio.'
        "</div></div>",
        unsafe_allow_html=True,
    )
    with st.form(f"login_{role}"):
        pin = st.text_input("PIN", type="password", placeholder="••••")
        submitted = st.form_submit_button("Entrar", type="primary", width="stretch")
    if submitted:
        sid = session_id()
        if ctx.pins.is_blocked(role, sid):
            st.error("Demasiados intentos. Espera unos minutos e inténtalo de nuevo.")
        elif verify_pin(pin, expected):
            ctx.pins.reset(role, sid)
            st.session_state[key] = now
            st.rerun()
        else:
            ctx.pins.record_failure(role, sid)
            st.error("PIN incorrecto.")
    render_footer()
    st.stop()
