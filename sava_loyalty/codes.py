"""One-time authorization codes: 6 digits, stored only as a keyed hash."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta

from .models import AuthCode, new_id

CODE_LENGTH = 6
_CODE_RE = re.compile(rf"\d{{{CODE_LENGTH}}}")


def generate_plain_code() -> str:
    return f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"


def is_well_formed(code: str) -> bool:
    return isinstance(code, str) and bool(_CODE_RE.fullmatch(code.strip()))


def hash_code(code: str, pepper: str) -> str:
    """HMAC-SHA256 of the code with a server-side pepper (never stored with the data)."""
    return hmac.new(pepper.encode(), code.strip().encode(), hashlib.sha256).hexdigest()


def build_auth_code(
    plain: str,
    pepper: str,
    now: datetime,
    ttl_minutes: int,
    staff_label: str,
    amount_cop: int | None = None,
) -> AuthCode:
    return AuthCode(
        id=new_id("code"),
        code_hash=hash_code(plain, pepper),
        created_at=now,
        expires_at=now + timedelta(minutes=ttl_minutes),
        staff_label=staff_label,
        amount_cop=amount_cop,
    )


def is_code_expired(code: AuthCode, now: datetime) -> bool:
    """Valid up to and including ``expires_at``; one second later it is expired."""
    return now > code.expires_at


STALE_CODE_GRACE = timedelta(days=1)


def stale_code_ids(
    codes: list[AuthCode], now: datetime, grace: timedelta = STALE_CODE_GRACE
) -> set[str]:
    """Codes nobody used and that expired more than ``grace`` ago: safe to delete.
    Used codes stay, because each stamp points to the code that authorized it."""
    return {c.id for c in codes if c.used_at is None and now > c.expires_at + grace}
