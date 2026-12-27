"""Staff sessions that survive a page reload, valid for 6 hours (pure logic, clock injected).

When someone opens Mostrador or Administración with the right PIN, the browser keeps a small
signed *token* in a cookie. The token never carries the PIN or any secret: it holds the business
link (slug), the profile (role), when the session started and a random id, signed with a server key
(HMAC-SHA256). The signature is also bound to a keyed fingerprint of the PIN as stored today, so
the token stops working as soon as that PIN changes.

On a reload the app accepts the token only if:

- the signature is right (nobody edited it) and its size and characters are the expected ones,
- it names this business and this profile (a token of business A never opens business B, and a
  Mostrador token never opens Administración),
- fewer than :data:`STAFF_SESSION_HOURS` hours have passed since the PIN was typed (the limit is
  absolute, so it also caps inactivity: no session lives longer than that, used or not),
- it was not closed with «Salir» (revoked) and the PIN was not changed since.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

STAFF_SESSION_HOURS = 6
STAFF_SESSION_SECONDS = STAFF_SESSION_HOURS * 3600
TOKEN_VERSION = 1
MAX_TOKEN_CHARS = 512
FUTURE_SKEW_SECONDS = 300  # a token "from the future" beyond this is rejected
COOKIE_PREFIX = "sava_fid_"

_NAME_PART_RE = re.compile(r"[a-z0-9-]{1,40}")
_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{1,400}\.[A-Za-z0-9_-]{43}")
_COOKIE_NAME_RE = re.compile(r"sava_fid_[a-z0-9-]{1,40}_[a-z0-9-]{1,40}")


class SessionKeyError(ValueError):
    """No server secret to derive the signing key from."""


def signing_key(*parts: str) -> bytes:
    """Signing key derived from server secrets (never from anything the browser sends)."""
    material = [p for p in parts if p]
    if not material:
        raise SessionKeyError("Se necesita al menos un secreto del servidor para firmar sesiones.")
    return hashlib.sha256(
        ("sava-fid-staff-session-v1\x00" + "\x00".join(material)).encode()
    ).digest()


def credential_fingerprint(key: bytes, slug: str, role: str, stored: str) -> str:
    """Keyed fingerprint of the PIN as stored today (hash or secret): changes when the PIN does.

    It is keyed with the server signing key, so even a short PIN cannot be guessed from it.
    """
    msg = f"pin\x00{slug}\x00{role}\x00{stored}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:32]


def cookie_name(slug: str, role: str) -> str:
    """Cookie that holds the session of one profile of one business."""
    if not _NAME_PART_RE.fullmatch(slug) or not _NAME_PART_RE.fullmatch(role):
        raise ValueError("Nombre de sesión no válido.")
    return f"{COOKIE_PREFIX}{role}_{slug}"


@dataclass(frozen=True)
class StaffSession:
    slug: str
    role: str
    issued_at: int  # UTC epoch seconds when the PIN was typed
    nonce: str

    @property
    def started(self) -> datetime:
        return datetime.fromtimestamp(self.issued_at, UTC)

    def expires_at(self, hours: float = STAFF_SESSION_HOURS) -> int:
        return self.issued_at + int(hours * 3600)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _mac(key: bytes, body: str, credential_fp: str) -> str:
    msg = f"{body}\x00{credential_fp}".encode()
    return _b64(hmac.new(key, msg, hashlib.sha256).digest())


def _epoch(now: datetime) -> int:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Naive datetimes are not allowed; use a timezone-aware datetime.")
    return int(now.timestamp())


def issue(
    key: bytes, slug: str, role: str, credential_fp: str, now: datetime
) -> tuple[StaffSession, str]:
    """New session for ``slug``/``role`` and its signed token (to be kept in the cookie)."""
    if not credential_fp:
        raise ValueError("Sin PIN guardado no hay sesión.")
    session = StaffSession(slug, role, _epoch(now), secrets.token_urlsafe(12))
    payload = {
        "v": TOKEN_VERSION,
        "n": session.slug,
        "r": session.role,
        "t": session.issued_at,
        "x": session.nonce,
    }
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    return session, f"{body}.{_mac(key, body, credential_fp)}"


def _parse(token: str) -> StaffSession | None:
    body = token.split(".", 1)[0]
    try:
        data = json.loads(_unb64(body))
        if not isinstance(data, dict) or data.get("v") != TOKEN_VERSION:
            return None
        issued = data["t"]
        if not isinstance(issued, int) or isinstance(issued, bool):
            return None
        return StaffSession(str(data["n"]), str(data["r"]), issued, str(data["x"]))
    except (ValueError, KeyError, TypeError):
        return None


class RevokedSessions:
    """Sessions closed with «Salir»: they stop working even if a browser still holds the cookie."""

    def __init__(self, hours: float = STAFF_SESSION_HOURS) -> None:
        self._hours = hours
        self._until: dict[str, int] = {}
        self._lock = threading.Lock()  # Streamlit runs each browser session in its own thread

    def revoke(self, session: StaffSession) -> None:
        with self._lock:
            self._until[session.nonce] = session.expires_at(self._hours) + FUTURE_SKEW_SECONDS

    def is_revoked(self, session: StaffSession, now: datetime) -> bool:
        current = _epoch(now)
        with self._lock:
            self._until = {n: t for n, t in self._until.items() if t > current}
            return session.nonce in self._until

    def __len__(self) -> int:
        with self._lock:
            return len(self._until)


def verify(
    token: str | None,
    key: bytes,
    *,
    slug: str,
    role: str,
    credential_fp: str | None,
    now: datetime,
    revoked: RevokedSessions | None = None,
    hours: float = STAFF_SESSION_HOURS,
) -> StaffSession | None:
    """The session in ``token`` if it may reopen ``slug``/``role`` right now, else ``None``."""
    if not token or not credential_fp or not isinstance(token, str):
        return None
    if len(token) > MAX_TOKEN_CHARS or not _TOKEN_RE.fullmatch(token):
        return None
    body, signature = token.split(".")
    if not hmac.compare_digest(signature, _mac(key, body, credential_fp)):
        return None
    session = _parse(token)
    if session is None or session.slug != slug or session.role != role:
        return None
    current = _epoch(now)
    if session.issued_at > current + FUTURE_SKEW_SECONDS:
        return None
    if current >= session.expires_at(hours):
        return None
    if revoked is not None and revoked.is_revoked(session, now):
        return None
    return session


def remaining_seconds(
    session: StaffSession, now: datetime, hours: float = STAFF_SESSION_HOURS
) -> int:
    """Life left for the cookie in the browser (until the session hours are up)."""
    return max(0, session.expires_at(hours) - _epoch(now))


def set_cookie_script(name: str, token: str, max_age: int) -> str:
    """Script that stores the signed token (never the PIN) in a first-party cookie."""
    if not _COOKIE_NAME_RE.fullmatch(name) or not _TOKEN_RE.fullmatch(token):
        raise ValueError("Cookie no válida.")
    attrs = f"; path=/; max-age={max(0, int(max_age))}; SameSite=Lax"
    return (
        "<script>(() => { const s = location.protocol === 'https:' ? '; Secure' : ''; "
        f"document.cookie = '{name}={token}{attrs}' + s; }})();</script>"
    )


def delete_cookie_script(name: str) -> str:
    """Script that removes the session cookie from the browser."""
    if not _COOKIE_NAME_RE.fullmatch(name):
        raise ValueError("Cookie no válida.")
    return (
        "<script>(() => { const s = location.protocol === 'https:' ? '; Secure' : ''; "
        f"document.cookie = '{name}=; path=/; max-age=0; SameSite=Lax' + s; }})();</script>"
    )
