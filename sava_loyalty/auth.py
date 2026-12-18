"""PIN checks, session timeout and brute-force throttling (all pure, clock injected)."""

from __future__ import annotations

import hmac
from collections import defaultdict, deque
from datetime import datetime, timedelta

from .clock import Clock


def verify_pin(candidate: str, expected: str) -> bool:
    """Constant-time PIN comparison. An empty expected PIN never matches."""
    if not expected or not isinstance(candidate, str):
        return False
    return hmac.compare_digest(candidate.encode(), expected.encode())


def session_is_valid(logged_in_at: datetime | None, now: datetime, timeout_hours: float) -> bool:
    return logged_in_at is not None and now - logged_in_at < timedelta(hours=timeout_hours)


class AttemptLimiter:
    """Allows ``max_attempts`` failures per key inside ``window_seconds``, then blocks."""

    def __init__(self, clock: Clock, max_attempts: int = 5, window_seconds: int = 300) -> None:
        self._clock = clock
        self._max = max_attempts
        self._window = timedelta(seconds=window_seconds)
        self._failures: dict[str, deque[datetime]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[datetime]:
        q = self._failures[key]
        cutoff = self._clock() - self._window
        while q and q[0] <= cutoff:
            q.popleft()
        return q

    def is_blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self._max

    def record_failure(self, key: str) -> None:
        self._prune(key).append(self._clock())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
