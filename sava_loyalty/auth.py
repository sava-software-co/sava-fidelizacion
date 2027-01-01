"""PIN checks, session timeout and brute-force throttling (all pure, clock injected)."""

from __future__ import annotations

import hashlib
import hmac
import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta

from .clock import Clock


def verify_pin(candidate: str, expected: str) -> bool:
    """Constant-time PIN comparison. An empty expected PIN never matches."""
    if not expected or not isinstance(candidate, str):
        return False
    return hmac.compare_digest(candidate.encode(), expected.encode())


MASTER_KEY_MIN = 10  # same minimum as SAVA Master
SUPPORT_IDLE = timedelta(minutes=30)


def usable_master_key(value: object) -> str:
    """SAVA's master key secret if it may open anything: not missing, short or the sample text."""
    key = str(value or "").strip()
    return key if len(key) >= MASTER_KEY_MIN and not key.startswith("cambia-esta") else ""


def verify_master_key(candidate: str, secret: object) -> bool:
    """Constant-time check against the secret: ``pbkdf2$<rounds>$<salt>$<hash>`` (hex) or text."""
    key = usable_master_key(secret)
    if not key or not isinstance(candidate, str) or not 0 < len(candidate) <= 128:
        return False
    if not key.startswith("pbkdf2$"):
        return verify_pin(candidate, key)
    try:
        _, rounds, salt, expected = key.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", candidate.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(digest, bytes.fromhex(expected))
    except (ValueError, OverflowError):
        return False


def master_key_mark(secret: object) -> str:
    """Identifies today's secret (server memory only), so changing it ends support sessions."""
    key = usable_master_key(secret)
    return hashlib.sha256(f"sava-support:{key}".encode()).hexdigest() if key else ""


def session_is_valid(logged_in_at: datetime | None, now: datetime, timeout_hours: float) -> bool:
    return logged_in_at is not None and now - logged_in_at < timedelta(hours=timeout_hours)


class AttemptLimiter:
    """Allows ``max_attempts`` failures per key inside ``window_seconds``, then blocks."""

    def __init__(self, clock: Clock, max_attempts: int = 5, window_seconds: int = 300) -> None:
        self._clock = clock
        self._max = max_attempts
        self._window = timedelta(seconds=window_seconds)
        self._failures: dict[str, deque[datetime]] = defaultdict(deque)
        self._lock = threading.Lock()  # Streamlit runs each browser session in its own thread

    def _prune(self, key: str) -> int:
        """Drop expired failures and return how many remain (empty keys are forgotten)."""
        q = self._failures.get(key)
        if q is None:
            return 0
        cutoff = self._clock() - self._window
        while q and q[0] <= cutoff:
            q.popleft()
        if not q:
            del self._failures[key]
            return 0
        return len(q)

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return self._prune(key) >= self._max

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._prune(key)
            self._failures[key].append(self._clock())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


class SessionLimiter:
    """Throttles one scope (``"staff"``, ``"lookup"``...) per browser session and in total.

    A session is blocked after ``per_session`` attempts within ``session_window`` seconds, so a
    stranger who keeps guessing only locks out their own browser, not the staff. The scope as a
    whole is blocked after ``in_total`` attempts within ``total_window`` seconds across every
    session, which caps guesses made from many sessions at once (60 per hour by default, the
    same ceiling as a single shared 5-per-5-minutes limit). ``reset`` clears one session only,
    so a successful login never refunds guesses spent by others.
    """

    def __init__(
        self,
        clock: Clock,
        per_session: int = 5,
        session_window: int = 300,
        in_total: int = 60,
        total_window: int = 3600,
    ) -> None:
        if in_total < per_session:
            raise ValueError("in_total debe ser mayor o igual a per_session.")
        self._session = AttemptLimiter(clock, per_session, session_window)
        self._total = AttemptLimiter(clock, in_total, total_window)

    @staticmethod
    def _key(scope: str, session: str) -> str:
        return f"{scope}:{session}"

    def is_blocked(self, scope: str, session: str) -> bool:
        return self._session.is_blocked(self._key(scope, session)) or self._total.is_blocked(scope)

    def record_failure(self, scope: str, session: str) -> None:
        self._session.record_failure(self._key(scope, session))
        self._total.record_failure(scope)

    def reset(self, scope: str, session: str) -> None:
        self._session.reset(self._key(scope, session))


class ScopedAttemptLimiter:
    """An :class:`AttemptLimiter` seen through one business: its keys never touch another's."""

    def __init__(self, inner: AttemptLimiter, scope: str) -> None:
        self._inner = inner
        self._scope = scope

    def _key(self, key: str) -> str:
        return f"{self._scope}|{key}"

    def is_blocked(self, key: str) -> bool:
        return self._inner.is_blocked(self._key(key))

    def record_failure(self, key: str) -> None:
        self._inner.record_failure(self._key(key))

    def reset(self, key: str) -> None:
        self._inner.reset(self._key(key))


class ScopedSessionLimiter:
    """A :class:`SessionLimiter` seen through one business (its total cap is per business too)."""

    def __init__(self, inner: SessionLimiter, scope: str) -> None:
        self._inner = inner
        self._scope = scope

    def _name(self, name: str) -> str:
        return f"{self._scope}|{name}"

    def is_blocked(self, name: str, session: str) -> bool:
        return self._inner.is_blocked(self._name(name), session)

    def record_failure(self, name: str, session: str) -> None:
        self._inner.record_failure(self._name(name), session)

    def reset(self, name: str, session: str) -> None:
        self._inner.reset(self._name(name), session)
