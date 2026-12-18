"""Streamlit glue: build the service once per process, page chrome, role gate."""

from __future__ import annotations

import base64
import contextlib
import html
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

import theme
from sava_loyalty.auth import AttemptLimiter, session_is_valid, verify_pin
from sava_loyalty.clock import Clock, system_clock
from sava_loyalty.config import AppConfig, ConfigError
from sava_loyalty.github_store import GitHubLocation, GitHubRepository, HttpGitHubClient
from sava_loyalty.models import Business
from sava_loyalty.repository import ExcelRepository, GoogleSheetsRepository, Repository
from sava_loyalty.sanitize import is_http_url
from sava_loyalty.services import LoyaltyService

ROOT = Path(__file__).resolve().parent.parent
SAVA_LOGO = ROOT / "assets" / "sava-logo.png"


@dataclass(frozen=True)
class Context:
    config: AppConfig
    repo: Repository
    service: LoyaltyService
    clock: Clock
    limiter: AttemptLimiter


def _build_repo(cfg: AppConfig) -> Repository:
    if cfg.storage_backend == "gsheets":
        return GoogleSheetsRepository.from_service_account(cfg.gcp_service_account, cfg.sheet_id)
    if cfg.storage_backend == "github":
        location = GitHubLocation(cfg.github_repo, cfg.github_path, cfg.github_branch)
        return GitHubRepository(HttpGitHubClient(cfg.github_token, location))
    path = Path(cfg.excel_path)
    return ExcelRepository(path if path.is_absolute() else ROOT / path)


@st.cache_resource(show_spinner=False)
def _context() -> Context:
    cfg = AppConfig.from_mapping(st.secrets.to_dict())
    repo = _build_repo(cfg)
    service = LoyaltyService(
        repo, system_clock, staff_pin=cfg.staff_pin, code_pepper=cfg.code_pepper
    )
    return Context(cfg, repo, service, system_clock, AttemptLimiter(system_clock))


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


def _img_data_uri(path: str) -> str | None:
    if is_http_url(path):
        return path
    file = Path(path) if Path(path).is_absolute() else ROOT / path
    if not file.is_file():
        return None
    mime = "image/png" if file.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(file.read_bytes()).decode()}"


def page_setup(title: str, *, require_business: bool = True) -> tuple[Context, Business | None]:
    """Common page start. Must be the first Streamlit call of every page."""
    business = None
    with contextlib.suppress(Exception):  # config problems are reported by load_context() below
        business = _context().service.get_business()
    st.set_page_config(
        page_title=f"{business.name} · {title}" if business else f"SAVA · {title}",
        page_icon="🎟️",
        layout="centered",
    )
    st.markdown(
        theme.css(business.primary_color if business else theme.ACCENT), unsafe_allow_html=True
    )
    ctx = load_context()
    business = ctx.service.get_business()
    if business is not None:
        render_brand(business)
    elif require_business:
        st.info("El negocio aún no está configurado. Entra a **Admin** para empezar.")
        render_footer()
        st.stop()
    return ctx, business


def render_brand(business: Business) -> None:
    logo = _img_data_uri(business.logo_path) if business.logo_path else None
    img = f'<img src="{html.escape(logo)}" alt="logo">' if logo else ""
    st.markdown(
        f'<div class="sava-brand">{img}<h1>{html.escape(business.name)}</h1></div>',
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    logo = _img_data_uri(str(SAVA_LOGO))
    img = f'<img src="{logo}" alt="SAVA">' if logo else ""
    st.markdown(
        f'<div class="sava-footer">{img}<span>Hecho por SAVA Software</span></div>',
        unsafe_allow_html=True,
    )


def require_role(ctx: Context, role: str, label: str) -> None:
    """PIN gate (constant-time check, throttled, session timeout). Stops the page if not logged in."""
    key = f"auth_{role}_at"
    expected = ctx.config.staff_pin if role == "staff" else ctx.config.admin_pin
    now = ctx.clock()
    if session_is_valid(st.session_state.get(key), now, ctx.config.session_hours):
        if st.sidebar.button(f"Cerrar sesión ({label})"):
            del st.session_state[key]
            st.rerun()
        return
    st.session_state.pop(key, None)
    st.subheader(f"Acceso: {label}")
    with st.form(f"login_{role}"):
        pin = st.text_input("PIN", type="password")
        submitted = st.form_submit_button("Entrar", type="primary")
    if submitted:
        if ctx.limiter.is_blocked(role):
            st.error("Demasiados intentos. Espera unos minutos e inténtalo de nuevo.")
        elif verify_pin(pin, expected):
            ctx.limiter.reset(role)
            st.session_state[key] = now
            st.rerun()
        else:
            ctx.limiter.record_failure(role)
            st.error("PIN incorrecto.")
    render_footer()
    st.stop()
