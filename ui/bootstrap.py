"""Streamlit glue: build the services once per process, pick the business, page chrome, PIN gate."""

from __future__ import annotations

import base64
import contextlib
import dataclasses
import hmac
import html
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

import theme
from sava_loyalty import guide, staff_session
from sava_loyalty import logo as logos
from sava_loyalty.auth import (
    SUPPORT_IDLE,
    AttemptLimiter,
    ScopedAttemptLimiter,
    ScopedSessionLimiter,
    SessionLimiter,
    master_key_mark,
    session_is_valid,
    verify_master_key,
)
from sava_loyalty.clock import Clock, system_clock
from sava_loyalty.config import AppConfig, ConfigError
from sava_loyalty.fingerprint import source_fingerprint
from sava_loyalty.github_store import (
    GitHubError,
    GitHubLocation,
    GitHubRepository,
    HttpGitHubClient,
)
from sava_loyalty.models import Business
from sava_loyalty.open_cards import CARD_MINUTES, CARD_ROLE, OpenCards
from sava_loyalty.partitioned_store import HttpFileStore, PartitionedClient
from sava_loyalty.repository import ExcelRepository, GoogleSheetsRepository, Repository
from sava_loyalty.services import LoyaltyService
from sava_loyalty.tenants import (
    DEFAULT_SLUG,
    BlobStore,
    LocalBlobStore,
    Tenant,
    TenantDirectory,
    TenantError,
    append_support_log,
)
from sava_loyalty.write_meter import WriteMeter
from ui import brand, browser_cookie
from ui.feedback import show_flash
from ui.stay import forget_typed

ROOT = Path(__file__).resolve().parent.parent

CUSTOMER = "customer"
STAFF = "staff"
ADMIN = "admin"
TENANT_PARAM = "n"  # ?n=<slug> picks the business; no parameter = the main business
_TENANT_KEY = "_sava_tenant"


class UnknownTenantError(LookupError):
    """The link names a business that does not exist (or is malformed)."""


@dataclass(frozen=True)
class Shared:
    """Everything that does not depend on the business: config, registry, attempt counters."""

    config: AppConfig
    clock: Clock
    directory: TenantDirectory
    limiter: AttemptLimiter
    pins: SessionLimiter
    lookups: SessionLimiter
    meter: WriteMeter
    master: AttemptLimiter


@dataclass(frozen=True)
class Context:
    """One business as seen by a page. PINs are checked through ``check_pin`` only."""

    config: AppConfig
    repo: Repository
    service: LoyaltyService
    clock: Clock
    limiter: ScopedAttemptLimiter
    pins: ScopedSessionLimiter
    lookups: ScopedSessionLimiter
    tenant: Tenant
    directory: TenantDirectory

    def check_pin(self, role: str, pin: str) -> bool:
        return self.directory.check_pin(self.tenant.slug, role, pin)


def _resolve_path(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def _build_repo(
    cfg: AppConfig, data_path: str | None = None, meter: WriteMeter | None = None
) -> Repository:
    """The data of one business. ``data_path`` is None for the main business."""
    if cfg.storage_backend == "gsheets":
        if data_path is not None:
            raise TenantError("Varios negocios requieren almacenamiento en GitHub o Excel.")
        return GoogleSheetsRepository.from_service_account(cfg.gcp_service_account, cfg.sheet_id)
    if cfg.storage_backend == "github":
        if data_path is not None and cfg.github_partitioned:
            # Opt-in: this business keeps catalogo.xlsx + one file per month in negocios/<slug>/.
            folder = data_path.removesuffix(".xlsx")
            GitHubLocation(cfg.github_repo, folder, cfg.github_branch)  # validates the path early
            files = HttpFileStore(cfg.github_token, cfg.github_repo, cfg.github_branch, meter)
            return GitHubRepository(PartitionedClient(files, folder, legacy_path=data_path))
        location = GitHubLocation(cfg.github_repo, data_path or cfg.github_path, cfg.github_branch)
        return GitHubRepository(HttpGitHubClient(cfg.github_token, location, meter=meter))
    return ExcelRepository(_resolve_path(data_path or cfg.excel_path))


def _registry_store(cfg: AppConfig, meter: WriteMeter | None = None) -> BlobStore | None:
    """Where the list of businesses lives (next to the data). None: only the main business."""
    return _data_file(cfg, "negocios.json", meter)


def _data_file(cfg: AppConfig, filename: str, meter: WriteMeter | None = None) -> BlobStore | None:
    """A SAVA file in the data folder. None: this backend keeps no loose files."""
    name = f"{cfg.data_dir}/{filename}" if cfg.data_dir else filename
    if cfg.storage_backend == "github":
        location = GitHubLocation(cfg.github_repo, name, cfg.github_branch)
        return HttpGitHubClient(cfg.github_token, location, meter=meter)
    if cfg.storage_backend == "excel":
        return LocalBlobStore(_resolve_path(name))
    return None


def _logo_store(cfg: AppConfig, data_path: str, meter: WriteMeter | None) -> BlobStore | None:
    """The business's logo file, beside its data. None: this backend cannot keep images."""
    name = logos.file_for(data_path)
    if cfg.storage_backend == "github":
        location = GitHubLocation(cfg.github_repo, name, cfg.github_branch)
        return HttpGitHubClient(cfg.github_token, location, meter=meter)
    if cfg.storage_backend == "excel":
        return LocalBlobStore(_resolve_path(name))
    return None


@st.cache_resource(show_spinner=False, max_entries=64)
def _stored_logo(code_version: str, data_path: str, reference: str) -> str:
    """Logo as a ``data:`` URI, read once per version. Raises (so it is not cached) when missing."""
    del reference  # only part of the cache key
    sh = _shared_for(code_version)
    store = _logo_store(sh.config, data_path, sh.meter)
    got = store.get_file() if store else None
    if got is None:
        raise FileNotFoundError(data_path)
    return logos.data_uri(got[0])


def logo_src(ctx: Context, business: Business | None) -> str | None:
    """``src`` of the logo, or None. A logo that cannot be read never closes the page."""
    if business is None or not business.logo_path:
        return None
    if not logos.is_stored(business.logo_path):
        src = brand.image_src(business.logo_path)
        # SAVA's own program shows the full official logo, never the small app icon.
        return brand.image_src(brand.LOGO_WHITE) if src == brand.image_src(brand.ICON) else src
    with contextlib.suppress(Exception):
        return _stored_logo(source_fingerprint(), ctx.tenant.data_path, business.logo_path)
    return None


@st.cache_resource(show_spinner=False, max_entries=64)
def _stored_seal(code_version: str, data_path: str, reference: str) -> str:
    """The stored logo at stamp size, made once per version."""
    uri = _stored_logo(code_version, data_path, reference)
    return logos.data_uri(logos.seal(base64.b64decode(uri.partition(",")[2])))


def seal_src(ctx: Context, business: Business | None) -> str | None:
    """Logo for the stamps: only a business with its own logo has one; the others keep the check."""
    if business is None or not logos.is_stored(business.logo_path or ""):
        return None
    with contextlib.suppress(Exception):
        return _stored_seal(source_fingerprint(), ctx.tenant.data_path, business.logo_path)
    return None


def waiting_logo(ctx: Context) -> str:
    """Logo that SAVA Master left beside the data of a business that is not set up yet.

    Returns the value for ``Business.logo_path`` ("" when there is none). An unreadable file never
    stops the setup.
    """
    with contextlib.suppress(Exception):
        store = _logo_store(ctx.config, ctx.tenant.data_path, shared().meter)
        got = store.get_file() if store else None
        if got:
            logos.prepare(got[0])  # raises when the file is not a valid image
            return logos.reference(got[0])
    return ""


def save_logo(ctx: Context, raw: bytes) -> str:
    """Keep the logo with the business's data. Returns the value for ``Business.logo_path``."""
    png = logos.prepare(raw)
    store = _logo_store(ctx.config, ctx.tenant.data_path, shared().meter)
    if store is None:
        raise ValueError("Este almacenamiento no guarda imágenes.")
    current = store.get_file()
    store.put_file(png, current[1] if current else None, f"logo: {ctx.tenant.slug}")
    return logos.reference(png)


def _master_key() -> str:
    """SAVA's master key, read live from Secrets (empty: it opens nothing)."""
    try:
        return str(st.secrets.get("MASTER_PASSWORD", "") or "")
    except Exception:  # noqa: BLE001 - no secrets file
        return ""


@st.cache_resource(show_spinner=False, max_entries=1)
def _shared_for(code_version: str) -> Shared:
    """One per code version: a redeploy builds a fresh one (see fingerprint.py)."""
    cfg = AppConfig.from_mapping(st.secrets.to_dict())
    default = Tenant(
        slug=DEFAULT_SLUG,
        name="SAVA",
        data_path=cfg.github_path if cfg.storage_backend == "github" else cfg.excel_path,
        nfc_enabled=cfg.nfc_enabled,
        is_default=True,
    )
    meter = WriteMeter(system_clock)
    directory = TenantDirectory(
        _registry_store(cfg, meter),
        default,
        system_clock,
        data_dir=cfg.data_dir,
        default_pins=(cfg.staff_pin, cfg.admin_pin),
    )
    return Shared(
        cfg,
        system_clock,
        directory,
        limiter=AttemptLimiter(system_clock),
        pins=SessionLimiter(system_clock),
        lookups=SessionLimiter(
            system_clock, per_session=6, session_window=600, in_total=150, total_window=3600
        ),
        meter=meter,
        master=AttemptLimiter(system_clock, 30, 3600),  # one cap for every business and role
    )


@st.cache_resource(show_spinner=False, max_entries=64)
def _business_for(
    code_version: str, slug: str, data_path: str
) -> tuple[Repository, LoyaltyService]:
    """Repository + service of one business, built only for a slug the registry knows."""
    shared = _shared_for(code_version)
    tenant_path = None if slug == shared.directory.default.slug else data_path
    repo = _build_repo(shared.config, tenant_path, shared.meter)
    directory = shared.directory
    service = LoyaltyService(
        repo,
        shared.clock,
        staff_pin=lambda pin: directory.check_pin(slug, STAFF, pin),
        code_pepper=shared.config.code_pepper,
    )
    return repo, service


def shared() -> Shared:
    return _shared_for(source_fingerprint())


def requested_slug() -> str | None:
    """Business named by the link (``?n=``), else the one this browser session already uses."""
    raw = st.query_params.get(TENANT_PARAM)
    if raw is not None and str(raw).strip():
        return str(raw).strip().lower()
    return st.session_state.get(_TENANT_KEY)


def context_for(slug: str | None) -> Context:
    sh = shared()
    tenant = sh.directory.resolve(slug)
    if tenant is None:
        raise UnknownTenantError(slug)
    repo, service = _business_for(source_fingerprint(), tenant.slug, tenant.data_path)
    # PINs never travel in the per-business config: pages must use ctx.check_pin().
    config = dataclasses.replace(
        sh.config, staff_pin="", admin_pin="", nfc_enabled=tenant.nfc_enabled
    )
    return Context(
        config,
        repo,
        service,
        sh.clock,
        ScopedAttemptLimiter(sh.limiter, tenant.slug),
        ScopedSessionLimiter(sh.pins, tenant.slug),
        ScopedSessionLimiter(sh.lookups, tenant.slug),
        tenant,
        sh.directory,
    )


def session_id() -> str:
    """A random id per browser session (never shown, only used to throttle attempts)."""
    if "_sava_sid" not in st.session_state:
        import secrets

        st.session_state["_sava_sid"] = secrets.token_hex(8)
    return st.session_state["_sava_sid"]


def _context() -> Context:
    return context_for(requested_slug())


def _remember(tenant: Tenant) -> None:
    """Keep the business for this browser session and show it in the address bar."""
    st.session_state[_TENANT_KEY] = tenant.slug
    if not tenant.is_default and st.query_params.get(TENANT_PARAM) != tenant.slug:
        st.query_params[TENANT_PARAM] = tenant.slug


def _notice(title: str, body: str) -> None:
    st.markdown(
        '<div class="sava-panel" style="text-align:center">'
        f'<div class="sava-h">{html.escape(title)}</div>'
        f'<div class="sava-note">{html.escape(body)}</div></div>',
        unsafe_allow_html=True,
    )


def store_unavailable(exc: BaseException) -> None:
    """The data could not be read: a clear notice and a retry button, never a broken page."""
    _notice(
        "No pudimos abrir los datos",
        f"{exc} Lo que ya estaba guardado no se pierde.",
    )
    if st.button("Reintentar", type="primary", width="stretch", key="retry_store"):
        st.rerun()


def load_context() -> Context:
    try:
        ctx = _context()
    except FileNotFoundError:
        st.error(
            "Falta `.streamlit/secrets.toml`. Copia `.streamlit/secrets.example.toml` "
            "y configura los PIN (ver README)."
        )
    except ConfigError as exc:
        st.error(str(exc))
    except UnknownTenantError:
        st.session_state.pop(_TENANT_KEY, None)
        _notice(
            "Este enlace no es válido",
            "Revisa que el enlace esté completo o pídele uno nuevo al negocio.",
        )
        render_footer()
    except GitHubError as exc:
        store_unavailable(exc)
    except TenantError as exc:
        st.error(str(exc))
    else:
        _remember(ctx.tenant)
        if not ctx.tenant.active:
            _notice(
                "Este programa de fidelización está en pausa",
                "Vuelve a intentarlo más tarde o pregunta en el negocio.",
            )
            render_footer()
            st.stop()
        return ctx
    st.stop()
    raise RuntimeError  # pragma: no cover - st.stop() raises


AUDIENCE_OF_VIEW = {"cliente": CUSTOMER, "mostrador": STAFF, "admin": ADMIN}
VIEW_LABEL = {CUSTOMER: "Programa de fidelidad", STAFF: "Mostrador", ADMIN: "Administración"}


def one_screen_setup(default_view: str) -> tuple[Context, Business | None, str]:
    """Start of the one-screen app: Cliente, Mostrador and Administración share one page.

    Returns the context, the business and the view picked in the selector at the top.
    """
    ctx, business = _start("Fidelización")
    header = st.empty()  # the business's brand always opens the page
    refresh_button(ctx)
    view = view_switcher(default_view)
    audience = AUDIENCE_OF_VIEW[view]
    _chrome(ctx, business, audience, view != "admin", "", "", header)
    return ctx, business, view


def _page_icon(business: Business | None) -> str:
    """Browser tab icon: the business's logo; SAVA's only when there is no business."""
    if business is not None:
        with contextlib.suppress(Exception):
            src = logo_src(_context(), business)
            return str(brand.ICON) if src == brand.image_src(brand.LOGO_WHITE) else src or "🎟️"
        return "🎟️"
    return str(brand.ICON) if brand.ICON.is_file() else "🎟️"


def _start(title: str) -> tuple[Context, Business | None]:
    business = None
    with contextlib.suppress(Exception):  # config problems are reported by load_context() below
        business = _context().service.get_business()
    st.set_page_config(
        page_title=f"{business.name} · {title}" if business else f"SAVA · {title}",
        page_icon=_page_icon(business),
        layout="wide",  # width is capped in theme.py: roomy on computers, full width on phones
        initial_sidebar_state="collapsed",
    )
    st.markdown(
        theme.css(
            business.primary_color if business else theme.ACCENT,
            hide_sidebar=True,
            style=business.style if business else "",
        ),
        unsafe_allow_html=True,
    )
    show_flash()  # the «Cambio guardado» left by a save that redrew the page
    ctx = load_context()
    return ctx, ctx.service.get_business()


def _chrome(
    ctx: Context,
    business: Business | None,
    audience: str,
    require_business: bool,
    tagline: str,
    eyebrow: str,
    header,
) -> None:
    """The header (business brand first; SAVA's bar only while there is no business)."""
    if business is None:
        header.markdown(
            brand.topbar_html("Fidelización", VIEW_LABEL[audience]), unsafe_allow_html=True
        )
    if audience == CUSTOMER:
        if business is not None:
            render_brand(
                business,
                logo=logo_src(ctx, business),
                tagline=tagline or _rule_tagline(ctx),
                eyebrow=eyebrow or guide.eyebrow(business),
                slot=header,
            )
        elif require_business:
            render_brand(None, tagline="Tu tarjeta de sellos digital", eyebrow="Próximamente")
    elif business is not None:
        header.markdown(
            brand.client_bar_html(business.name, logo_src(ctx, business), VIEW_LABEL[audience]),
            unsafe_allow_html=True,
        )
    else:
        render_brand(None, tagline="Configura tu programa de fidelización", eyebrow="Primer paso")
    if business is None and require_business:
        st.info("El negocio aún no está configurado. Entra a **Administración** para empezar.")
        if st.button("Ir a Administración", type="primary", width="stretch"):
            go_to_view("admin")
        render_footer()
        st.stop()


def _rule_tagline(ctx: Context) -> str:
    """ "Junta 5 sellos y gana: Corte gratis" from the active rule (empty when there is none)."""
    return guide.promise(ctx.service.get_active_rule())


def render_brand(
    business: Business | None,
    *,
    logo: str | None = None,
    tagline: str = "",
    eyebrow: str = "",
    slot=None,
) -> None:
    """Customer hero: the business's logo (or initials). Without a business: SAVA's hummingbird."""
    name = business.name if business else "SAVA Fidelización"
    (slot or st).markdown(
        brand.hero_html(name, logo, tagline, eyebrow=eyebrow, bird_fallback=business is None),
        unsafe_allow_html=True,
    )


def section(title: str) -> None:
    """Section title with the SAVA blue accent bar."""
    st.markdown(f'<div class="sava-section">{html.escape(title)}</div>', unsafe_allow_html=True)


VIEW_PARAM = "vista"
VIEWS = {"cliente": "Cliente", "mostrador": "Mostrador", "admin": "Administración"}
_NEXT_VIEW = "_next_view"


def go_to_view(view: str) -> None:
    """Switch the one-screen selector to another view (Cliente, Mostrador, Administración)."""
    if view in VIEWS:
        st.session_state[_NEXT_VIEW] = view
        st.rerun()


def view_switcher(default: str) -> str:
    """Segmented control at the top: the three views live on one screen, no page changes.

    The first view comes from ``?vista=`` (or the route that was opened) and the choice is
    written back to the address so a reload keeps it.
    """
    key = f"view_switch_{default}"
    pending = st.session_state.pop(_NEXT_VIEW, None)
    if pending in VIEWS:
        st.session_state[key] = pending
    elif key not in st.session_state:
        asked = str(st.query_params.get(VIEW_PARAM, "")).strip().lower()
        st.session_state[key] = asked if asked in VIEWS else default
    with st.container(key="viewswitch"):
        chosen = st.segmented_control(
            "Vista",
            list(VIEWS),
            format_func=VIEWS.get,
            key=key,
            label_visibility="collapsed",
            width="stretch",
            required=True,  # tapping the open view again keeps it
        )
    if st.query_params.get(VIEW_PARAM) != chosen:
        st.query_params[VIEW_PARAM] = chosen
    return chosen


def render_footer() -> None:
    st.markdown(brand.footer_html(), unsafe_allow_html=True)


def refresh_button(ctx: Context) -> None:
    """Small "Actualizar" pill in the top bar: re-reads the data and redraws the page."""
    with st.container(key="refreshbar"):
        if st.button(
            "Actualizar",
            key="refresh_btn",
            icon=":material/refresh:",
            help="Ver los cambios más recientes",
        ):
            invalidate = getattr(ctx.repo, "invalidate", None)
            if callable(invalidate):
                invalidate()
            st.rerun()


@dataclass(frozen=True)
class _StaffCookie:
    """Keeps one staff profile of one business logged in across reloads (signed cookie)."""

    slug: str
    role: str
    fingerprint: Callable[[bytes], str | None]  # keyed fingerprint of today's PIN, or None

    @property
    def name(self) -> str:
        return staff_session.cookie_name(self.slug, self.role)


@st.cache_resource(show_spinner=False)
def _revoked_sessions() -> staff_session.RevokedSessions:
    """Sessions closed with «Salir», shared by every browser session of this server."""
    return staff_session.RevokedSessions()


def _session_signing_key() -> bytes:
    """Signing key of staff sessions, derived from the server's ``code_pepper`` secret."""
    return staff_session.signing_key("staff-session", shared().config.code_pepper)


def cookie_slot():
    """Invisible container for cookie scripts. It is drawn on EVERY run, used or not: an element
    that comes and goes shifts everything under it and the browser rebuilds it from scratch."""
    return st.container(key="sava_cookie")


@st.cache_resource(show_spinner=False)
def _open_cards() -> OpenCards:
    return OpenCards()


def remember_card(ctx: Context, phone: str) -> None:
    """Keep this customer's card open if the page reloads (see ``open_cards.py``)."""
    st.session_state["_card_token"] = token = _open_cards().open(
        ctx.tenant.slug, phone, ctx.clock()
    )
    st.session_state["_card_script"] = staff_session.set_cookie_script(
        staff_session.cookie_name(ctx.tenant.slug, CARD_ROLE), token, CARD_MINUTES * 60
    )


def restore_card(ctx: Context) -> str | None:
    """Phone of the card this browser had open before a reload. Read once per session."""
    if "_card_token" in st.session_state:
        return None
    token = browser_cookie.read(staff_session.cookie_name(ctx.tenant.slug, CARD_ROLE))
    if token is None:
        return None  # the browser has not answered yet: try again on the next run
    st.session_state["_card_token"] = token
    return _open_cards().phone(ctx.tenant.slug, token, ctx.clock())


def forget_card(ctx: Context) -> None:
    _open_cards().close(st.session_state.get("_card_token"))
    st.session_state["_card_token"] = None
    st.session_state["_card_script"] = staff_session.delete_cookie_script(
        staff_session.cookie_name(ctx.tenant.slug, CARD_ROLE)
    )


def write_card_cookie(ctx: Context, slot) -> None:
    if "_card_token" not in st.session_state:
        browser_cookie.ask(slot, staff_session.cookie_name(ctx.tenant.slug, CARD_ROLE))
    script = st.session_state.pop("_card_script", None)
    if script:
        slot.html(script, unsafe_allow_javascript=True)


def _restore_session(key: str, persist: _StaffCookie, now) -> None:
    """After a reload: reopen the profile with the browser's signed token, if still valid."""
    token = browser_cookie.read(persist.name)
    if not token:
        return
    signing = _session_signing_key()
    fp = persist.fingerprint(signing)
    session = staff_session.verify(
        token,
        signing,
        slug=persist.slug,
        role=persist.role,
        credential_fp=fp,
        now=now,
        revoked=_revoked_sessions(),
    )
    if session is None:
        st.session_state[f"{key}_del"] = True  # expired, revoked, edited or old PIN: drop it
        browser_cookie.forget(persist.name)
        return
    st.session_state[key] = session.started  # keeps the original start: 6 h is absolute
    st.session_state[f"{key}_session"] = session
    st.session_state[f"{key}_fp"] = fp


def _still_allowed(key: str, persist: _StaffCookie, now) -> bool:
    """A kept session ends when the PIN changes or «Salir» was pressed in another tab."""
    session = st.session_state.get(f"{key}_session")
    if session is None:
        return True
    if _revoked_sessions().is_revoked(session, now):
        return False
    fp = persist.fingerprint(_session_signing_key())
    stored = st.session_state.get(f"{key}_fp") or ""
    return bool(fp) and hmac.compare_digest(fp, stored)


def _start_session(key: str, persist: _StaffCookie | None, now) -> None:
    st.session_state[key] = now
    st.session_state.pop(f"{key}_out", None)
    if persist is None:
        return
    signing = _session_signing_key()
    fp = persist.fingerprint(signing)
    if not fp:
        return
    session, token = staff_session.issue(signing, persist.slug, persist.role, fp, now)
    st.session_state[f"{key}_session"] = session
    st.session_state[f"{key}_fp"] = fp
    st.session_state[f"{key}_pending"] = token


def _end_session(key: str, persist: _StaffCookie | None) -> None:
    session = st.session_state.pop(f"{key}_session", None)
    if session is not None:
        _revoked_sessions().revoke(session)
    for suffix in ("", "_fp", "_pending", "_support"):
        st.session_state.pop(f"{key}{suffix}", None)
    forget_typed()
    if persist is not None:
        st.session_state[f"{key}_out"] = True  # this tab still sends the old cookie: never reuse
        st.session_state[f"{key}_del"] = True


def _log_support(key: str, now) -> None:
    """Durable trail of a support login, next to the list of businesses. It never blocks the login."""
    log = logging.getLogger("sava.access")
    log.warning("SAVA support login: %s", key)
    try:
        sh = shared()
        store = _data_file(sh.config, "soporte.json", sh.meter)
        if store is not None:
            append_support_log(store, key, now)
    except Exception:  # noqa: BLE001 - losing one entry is better than locking SAVA out
        log.exception("Support login could not be recorded")


def _support_ok(key: str, now) -> bool:
    """SAVA's support session: 30 idle minutes, and it ends when the master key changes."""
    support = st.session_state.get(f"{key}_support")
    if not support:
        return True  # a normal staff session
    mark, used = support
    if mark != master_key_mark(_master_key()) or now - used >= SUPPORT_IDLE:
        return False
    st.session_state[f"{key}_support"] = (mark, now)
    return True


def _pin_gate(
    *,
    key: str,
    role: str,
    label: str,
    clock: Clock,
    session_hours: float,
    check,
    limiter: SessionLimiter | ScopedSessionLimiter,
    hint: str,
    persist: _StaffCookie | None = None,
) -> None:
    """PIN gate (constant-time check, throttled, session timeout). Stops the page if not logged in.

    With ``persist`` the login also survives a page reload through a signed cookie, for the same
    ``session_hours`` counted from the moment the PIN was typed.
    """
    now = clock()
    slot = cookie_slot()
    if (
        persist is not None
        and key not in st.session_state
        and not st.session_state.get(f"{key}_out")
    ):
        browser_cookie.ask(slot, persist.name)
        _restore_session(key, persist, now)
    valid = session_is_valid(st.session_state.get(key), now, session_hours)
    if valid and persist is not None and not _still_allowed(key, persist, now):
        valid = False
    if valid and not _support_ok(key, now):
        valid = False
    if valid:
        pending = st.session_state.pop(f"{key}_pending", None)
        session = st.session_state.get(f"{key}_session")
        if persist is not None and pending and session is not None:
            life = staff_session.remaining_seconds(session, now, session_hours)
            slot.html(
                staff_session.set_cookie_script(persist.name, pending, life),
                unsafe_allow_javascript=True,
            )
        with st.container(key="sessionbar"):
            left, right = st.columns([1, 1], vertical_alignment="center")
        left.markdown(
            f'<span class="sava-chip">🔓 Sesión: {html.escape(label)}</span>',
            unsafe_allow_html=True,
        )
        if right.button("Salir", key=f"logout_{role}", width="stretch"):
            _end_session(key, persist)
            st.rerun()
        return
    if st.session_state.get(key) is not None:
        _end_session(key, persist)  # timed out (or PIN changed): close it everywhere
    st.session_state.pop(key, None)
    if persist is not None and st.session_state.pop(f"{key}_del", False):
        slot.html(staff_session.delete_cookie_script(persist.name), unsafe_allow_javascript=True)
    st.markdown(
        '<div class="sava-panel" style="text-align:center">'
        '<div style="font-size:2rem">🔒</div>'
        f'<div class="sava-h">Acceso: {html.escape(label)}</div>'
        f'<div class="sava-note">{html.escape(hint)}</div></div>',
        unsafe_allow_html=True,
    )
    with st.form(f"login_{role}"):
        pin = st.text_input("PIN", type="password", placeholder="••••")
        submitted = st.form_submit_button("Entrar", type="primary", width="stretch")
    if submitted:
        sid = session_id()
        if limiter.is_blocked(role, sid):
            st.error("Demasiados intentos. Espera unos minutos e inténtalo de nuevo.")
        elif check(pin):
            limiter.reset(role, sid)
            _start_session(key, persist, now)
            st.rerun()
        elif not shared().master.is_blocked("master") and verify_master_key(
            pin, _master_key()
        ):  # only here: never on the customer's card
            limiter.reset(role, sid)
            _start_session(key, None, now)  # not remembered by the browser
            st.session_state[f"{key}_support"] = (master_key_mark(_master_key()), now)
            _log_support(key, now)
            st.rerun()
        else:
            limiter.record_failure(role, sid)
            shared().master.record_failure("master")
            st.error("PIN incorrecto.")
    render_footer()
    st.stop()


def require_role(ctx: Context, role: str, label: str) -> None:
    """PIN gate of one business: a login never carries over to another business.

    The login lasts :data:`staff_session.STAFF_SESSION_HOURS` hours, also after a reload.
    """
    slug = ctx.tenant.slug
    _pin_gate(
        key=f"auth_{slug}_{role}_at",
        role=role,
        label=label,
        clock=ctx.clock,
        session_hours=staff_session.STAFF_SESSION_HOURS,
        check=lambda pin: ctx.check_pin(role, pin),
        limiter=ctx.pins,
        hint=f"La sesión queda abierta {staff_session.STAFF_SESSION_HOURS} horas.",
        persist=_StaffCookie(
            slug, role, lambda signing: ctx.directory.session_fingerprint(slug, role, signing)
        ),
    )
