"""Several businesses in one app: the tenant registry, per-tenant PINs and slugs (pure logic).

Each business ("tenant") has its own link (``?n=<slug>``), its own data file and its own PINs.
The business the app was first set up for is the *default* tenant: it keeps its original data
file and the PINs in ``st.secrets``, and it answers links without ``?n=`` so printed QR codes and
NFC tags keep working. Every other tenant is listed in a small JSON registry stored next to the
data, with its PINs saved only as salted PBKDF2 hashes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import random
import re
import secrets
import threading
import time
import unicodedata
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

from .auth import verify_pin
from .clock import Clock, bogota_date, from_iso, to_iso
from .staff_session import credential_fingerprint

SLUG_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]{1,30}[a-z0-9])")
DEFAULT_SLUG = "sava"
# Words that look like pages or SAVA itself: never a client's link.
RESERVED_SLUGS = frozenset(
    {
        DEFAULT_SLUG,
        "admin",
        "administracion",
        "api",
        "app",
        "cliente",
        "clientes",
        "mostrador",
        "negocio",
        "negocios",
        "nfc",
        "principal",
        "prueba-sava",
        "sava-software",
        "seguimiento",
        "static",
        "soporte",
    }
)
# SAVA's own sales demos: without PINs of their own they open with the app's PINs (``st.secrets``).
# A client's business never does: with no PIN stored it stays closed.
SHARED_PIN_SLUGS = frozenset({"perfumes-demo", "celulares-demo"})
STAFF = "staff"
ADMIN = "admin"
PBKDF2_ITERATIONS = 600_000  # OWASP for PBKDF2-SHA256; older hashes keep their own count
STAFF_PIN_DIGITS = 6
ADMIN_PIN_DIGITS = 8
CUSTOM_PIN_MIN = 6
CUSTOM_PIN_MAX = 12
REGISTRY_VERSION = 1
MAX_RETRIES = 5


class TenantError(ValueError):
    """Raised with a Spanish message for the SAVA admin."""


class StoreConflictError(RuntimeError):
    """The registry changed between read and write; the caller retries on fresh data."""


MAX_OUTAGE_SECONDS = 300.0  # the last good list of businesses is used this long, no more


def backoff(attempt: int) -> None:
    """Short random wait before retrying a save that clashed.

    GitHub answers 409 to parallel commits in one repository even when they touch different files, so
    several businesses saving at once must not retry in lockstep.
    """
    time.sleep(random.uniform(0.5, 1.0) * 0.15 * 2**attempt)  # noqa: S311 - not security


class BlobStore(Protocol):
    """One file read and written whole, with optimistic locking through a version token."""

    def get_file(self) -> tuple[bytes, str] | None: ...
    def put_file(self, content: bytes, sha: str | None, message: str) -> str: ...


# ------------------------------------------------------------------ slugs and PINs
def is_valid_slug(slug: str) -> bool:
    return isinstance(slug, str) and SLUG_RE.fullmatch(slug) is not None


def suggest_slug(name: str) -> str:
    """``"Barbería El Paisa"`` -> ``"barberia-el-paisa"`` (may still need editing)."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")
    return slug[:32].strip("-")


def hash_pin(pin: str, *, salt: bytes | None = None, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Salted PBKDF2-SHA256: ``pbkdf2_sha256$<iterations>$<salt>$<hash>`` (base64)."""
    if not pin:
        raise TenantError("El PIN no puede estar vacío.")
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, iterations)
    b64 = base64.b64encode
    return f"pbkdf2_sha256${iterations}${b64(salt).decode()}${b64(digest).decode()}"


def check_pin_hash(candidate: str, stored: str) -> bool:
    """Constant-time check of ``candidate`` against a :func:`hash_pin` value."""
    if not candidate or not isinstance(candidate, str) or not stored:
        return False
    try:
        algo, iterations, salt_b64, hash_b64 = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        salt, expected = base64.b64decode(salt_b64), base64.b64decode(hash_b64)
        digest = hashlib.pbkdf2_hmac("sha256", candidate.encode(), salt, int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)


def _too_easy(pin: str) -> bool:
    """All digits equal, or a straight run like 123456 / 987654."""
    if len(set(pin)) == 1:
        return True
    steps = {int(b) - int(a) for a, b in zip(pin, pin[1:], strict=False)}
    return steps in ({1}, {-1})


def generate_pin(digits: int) -> str:
    """Random numeric PIN from the OS CSPRNG, never a trivial pattern."""
    while True:
        pin = "".join(str(secrets.randbelow(10)) for _ in range(digits))
        if not _too_easy(pin):
            return pin


def validate_pin(pin: str, label: str) -> str:
    """A PIN chosen by SAVA: digits only, 6 to 12 of them, not an obvious pattern."""
    pin = str(pin).strip()
    if not (pin.isascii() and pin.isdigit() and CUSTOM_PIN_MIN <= len(pin) <= CUSTOM_PIN_MAX):
        raise TenantError(
            f"El PIN {label} debe tener solo números, de {CUSTOM_PIN_MIN} a {CUSTOM_PIN_MAX} dígitos."
        )
    if _too_easy(pin):
        raise TenantError(f"El PIN {label} es muy fácil de adivinar (evita 111111 o 123456).")
    return pin


def choose_pins(staff_pin: str | None = None, admin_pin: str | None = None) -> tuple[str, str]:
    """The (staff, admin) pair: the ones given (validated), random for the rest.

    SAVA may type the same PIN for both roles when a client asks for it. A generated PIN
    never equals the other one.
    """
    staff = validate_pin(staff_pin, "del mostrador") if staff_pin else None
    admin = validate_pin(admin_pin, "de administración") if admin_pin else None
    if staff and admin:
        return staff, admin
    while True:
        staff_final = staff or generate_pin(STAFF_PIN_DIGITS)
        admin_final = admin or generate_pin(ADMIN_PIN_DIGITS)
        if staff_final != admin_final:
            return staff_final, admin_final


# ------------------------------------------------------------------ tenant model
@dataclass(frozen=True)
class Tenant:
    slug: str
    name: str
    data_path: str
    staff_pin_hash: str = ""
    admin_pin_hash: str = ""
    nfc_enabled: bool = False
    active: bool = True
    created_at: str = ""
    is_default: bool = False

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data.pop("is_default")
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> Tenant:
        slug = str(raw.get("slug", ""))
        if not is_valid_slug(slug):
            raise TenantError("El registro de negocios tiene un enlace no válido.")
        return cls(
            slug=slug,
            name=str(raw.get("name", "")),
            data_path=str(raw.get("data_path", "")),
            staff_pin_hash=str(raw.get("staff_pin_hash", "")),
            admin_pin_hash=str(raw.get("admin_pin_hash", "")),
            nfc_enabled=bool(raw.get("nfc_enabled", False)),
            active=bool(raw.get("active", True)),
            created_at=str(raw.get("created_at", "")),
        )


def parse_registry(content: bytes | None) -> list[Tenant]:
    if not content:
        return []
    try:
        raw = json.loads(content.decode("utf-8"))
        items = raw.get("tenants", []) if isinstance(raw, dict) else []
        tenants = [Tenant.from_dict(item) for item in items if isinstance(item, dict)]
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError) as exc:
        raise TenantError("El registro de negocios está dañado.") from exc
    return [t for t in tenants if t.slug != DEFAULT_SLUG]


def dump_registry(tenants: list[Tenant]) -> bytes:
    body = {"version": REGISTRY_VERSION, "tenants": [t.to_dict() for t in tenants]}
    return (json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


@dataclass(frozen=True)
class NewPins:
    tenant: Tenant
    staff_pin: str
    admin_pin: str


# ------------------------------------------------------------------ the directory
class TenantDirectory:
    """Reads and changes the registry. The default tenant is synthesized, never stored."""

    def __init__(
        self,
        store: BlobStore | None,
        default: Tenant,
        clock: Clock,
        *,
        data_dir: str,
        default_pins: tuple[str, str],
        cache_seconds: float = 30.0,
    ) -> None:
        if not default.is_default:
            default = replace(default, is_default=True)
        self._store = store
        self._default = default
        self._clock = clock
        self._data_dir = data_dir.rstrip("/")
        self._default_staff, self._default_admin = default_pins
        self._ttl = cache_seconds
        self._cache: tuple[float, list[Tenant]] | None = None
        self._last_good: tuple[float, list[Tenant]] | None = None
        self._lock = threading.RLock()

    @property
    def supports_many(self) -> bool:
        return self._store is not None

    @property
    def default(self) -> Tenant:
        return self._default

    def invalidate(self) -> None:
        with self._lock:
            self._cache = None

    def _load(self) -> tuple[list[Tenant], str | None]:
        if self._store is None:
            return [], None
        got = self._store.get_file()
        if got is None:
            return [], None
        content, sha = got
        # The file never decides where data lives: the path always follows the slug.
        tenants = [
            replace(t, data_path=self.data_path_for(t.slug)) for t in parse_registry(content)
        ]
        return tenants, sha

    def others(self) -> list[Tenant]:
        """Registered tenants (cached a few seconds so pages do not hit storage every run)."""
        with self._lock:
            if self._cache and time.monotonic() - self._cache[0] < self._ttl:
                return list(self._cache[1])
            try:
                tenants, _ = self._load()
            except Exception as exc:
                # A short outage must not close every page. A bad token or file still fails.
                known, now = self._last_good, time.monotonic()
                if (
                    not getattr(exc, "transient", False)
                    or known is None
                    or now - known[0] > MAX_OUTAGE_SECONDS
                ):
                    raise
                self._cache = (now, known[1])
                return list(known[1])
            self._cache = self._last_good = (time.monotonic(), tenants)
            return list(tenants)

    def all(self) -> list[Tenant]:
        return [self._default, *sorted(self.others(), key=lambda t: t.name.lower())]

    def get(self, slug: str) -> Tenant | None:
        if slug == self._default.slug:
            return self._default
        if not is_valid_slug(slug):
            return None
        return next((t for t in self.others() if t.slug == slug), None)

    def resolve(self, slug: str | None) -> Tenant | None:
        """``None``/empty -> default tenant; unknown or malformed -> ``None`` (never created)."""
        if slug is None or not str(slug).strip():
            return self._default
        return self.get(str(slug).strip().lower())

    def check_pin(self, slug: str, role: str, candidate: str) -> bool:
        tenant = self.get(slug)
        if tenant is None or not tenant.active:
            return False
        stored = tenant.staff_pin_hash if role == STAFF else tenant.admin_pin_hash
        if tenant.is_default or (not stored and tenant.slug in SHARED_PIN_SLUGS):
            expected = self._default_staff if role == STAFF else self._default_admin
            return verify_pin(candidate, expected)
        return check_pin_hash(candidate, stored)

    def session_fingerprint(self, slug: str, role: str, key: bytes) -> str | None:
        """Keyed fingerprint of the PIN this profile uses today (``None``: it cannot log in).

        A staff session token is bound to it, so changing or removing the PIN, or turning the
        business off, ends every session that was opened with the old one. The PIN itself never
        leaves this class.
        """
        if role not in (STAFF, ADMIN):
            return None
        tenant = self.get(slug)
        if tenant is None or not tenant.active:
            return None
        stored = tenant.staff_pin_hash if role == STAFF else tenant.admin_pin_hash
        if tenant.is_default or (not stored and tenant.slug in SHARED_PIN_SLUGS):
            stored = self._default_staff if role == STAFF else self._default_admin
        if not stored:
            return None
        return credential_fingerprint(key, tenant.slug, role, stored)

    def data_path_for(self, slug: str) -> str:
        return (
            f"{self._data_dir}/negocios/{slug}.xlsx" if self._data_dir else f"negocios/{slug}.xlsx"
        )

    # ---------------------------------------------------------------- changes
    def _change(self, edit: Callable[[list[Tenant]], list[Tenant]], message: str) -> list[Tenant]:
        if self._store is None:
            raise TenantError("Varios negocios requieren almacenamiento en GitHub o Excel.")
        with self._lock:
            for attempt in range(MAX_RETRIES):
                tenants, sha = self._load()
                updated = edit(list(tenants))
                try:
                    self._store.put_file(dump_registry(updated), sha, message)
                except StoreConflictError:
                    if attempt == MAX_RETRIES - 1:
                        raise
                    backoff(attempt)
                    continue
                self._cache = (time.monotonic(), updated)
                return updated
        raise RuntimeError("unreachable")  # pragma: no cover

    def create(
        self,
        name: str,
        slug: str,
        *,
        nfc_enabled: bool = False,
        staff_pin: str | None = None,
        admin_pin: str | None = None,
    ) -> NewPins:
        """Add a business. PINs not given are generated; given ones are validated first."""
        name = " ".join(str(name).split())
        slug = str(slug).strip().lower()
        if len(name) < 2 or len(name) > 60:
            raise TenantError("Escribe el nombre del negocio (2 a 60 caracteres).")
        if not is_valid_slug(slug):
            raise TenantError(
                "El enlace solo puede tener letras minúsculas sin tilde, números y guiones "
                "(3 a 32 caracteres, sin guion al inicio ni al final)."
            )
        if slug in RESERVED_SLUGS:
            raise TenantError("Ese enlace está reservado. Elige otro.")
        staff, admin = choose_pins(staff_pin, admin_pin)
        tenant = Tenant(
            slug=slug,
            name=name,
            data_path=self.data_path_for(slug),
            staff_pin_hash=hash_pin(staff),
            admin_pin_hash=hash_pin(admin),
            nfc_enabled=nfc_enabled,
            created_at=to_iso(self._clock()),
        )

        def edit(tenants: list[Tenant]) -> list[Tenant]:
            if any(t.slug == slug for t in tenants):
                raise TenantError("Ya existe un negocio con ese enlace.")
            return [*tenants, tenant]

        self._change(edit, f"negocios: alta de {slug}")
        return NewPins(tenant, staff, admin)

    def _update(self, slug: str, change: Callable[[Tenant], Tenant], message: str) -> Tenant:
        if slug == self._default.slug:
            raise TenantError("El negocio principal se configura en los secretos de la app.")
        result: list[Tenant] = []

        def edit(tenants: list[Tenant]) -> list[Tenant]:
            out = []
            for t in tenants:
                if t.slug == slug:
                    t = change(t)
                    result.append(t)
                out.append(t)
            if not result:
                raise TenantError("No existe un negocio con ese enlace.")
            return out

        self._change(edit, message)
        return result[-1]

    def reset_pins(
        self, slug: str, *, staff_pin: str | None = None, admin_pin: str | None = None
    ) -> NewPins:
        """Replace both PINs; the ones not given are generated."""
        staff, admin = choose_pins(staff_pin, admin_pin)
        tenant = self._update(
            slug,
            lambda t: replace(t, staff_pin_hash=hash_pin(staff), admin_pin_hash=hash_pin(admin)),
            f"negocios: nuevos PIN de {slug}",
        )
        return NewPins(tenant, staff, admin)

    def set_active(self, slug: str, active: bool) -> Tenant:
        verb = "activa" if active else "pausa"
        return self._update(slug, lambda t: replace(t, active=active), f"negocios: {verb} {slug}")

    def set_nfc(self, slug: str, enabled: bool) -> Tenant:
        return self._update(
            slug, lambda t: replace(t, nfc_enabled=enabled), f"negocios: nfc {slug}"
        )


# ------------------------------------------------------------------ stores
class MemoryBlobStore:
    """In-memory :class:`BlobStore` for tests."""

    def __init__(self) -> None:
        self.content: bytes | None = None
        self.version = 0

    def get_file(self) -> tuple[bytes, str] | None:
        return None if self.content is None else (self.content, str(self.version))

    def put_file(self, content: bytes, sha: str | None, message: str) -> str:
        current = None if self.content is None else str(self.version)
        if sha != current:
            raise StoreConflictError(message)
        self.content, self.version = content, self.version + 1
        return str(self.version)


class LocalBlobStore:
    """:class:`BlobStore` on a local file (Excel backend); the version token is a content hash."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    @staticmethod
    def _sha(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def get_file(self) -> tuple[bytes, str] | None:
        if not self._path.is_file():
            return None
        content = self._path.read_bytes()
        return content, self._sha(content)

    def put_file(self, content: bytes, sha: str | None, message: str) -> str:
        with self._lock:
            got = self.get_file()
            if (got[1] if got else None) != sha:
                raise StoreConflictError(message)
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_bytes(content)
            tmp.replace(self._path)
            return self._sha(content)


def append_support_log(store: BlobStore, where: str, now: datetime) -> None:
    """Add one SAVA support login to its file (the last 500 are kept)."""
    for attempt in range(MAX_RETRIES):
        got = store.get_file()
        entries = json.loads(got[0]) if got else []
        entries = [*entries, {"fecha": now.isoformat(timespec="seconds"), "ingreso": where}][-500:]
        content = json.dumps(entries, ensure_ascii=False, indent=1).encode("utf-8")
        try:
            store.put_file(content, got[1] if got else None, "Ingreso de soporte SAVA")
            return
        except StoreConflictError:
            if attempt == MAX_RETRIES - 1:
                raise
            backoff(attempt)


def created_label(tenant: Tenant) -> str:
    """Short creation date for lists ("18/12/2026"), empty when unknown."""
    try:
        return f"{bogota_date(from_iso(tenant.created_at)):%d/%m/%Y}"
    except ValueError:
        return ""
