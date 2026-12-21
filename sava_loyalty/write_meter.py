"""Counts GitHub writes per hour so SAVA sees capacity before GitHub throttles it.

Every business saves as its own commit, and all businesses of one data repository share one token.
GitHub documents a secondary limit of about 500 content-creating requests per hour (the scope of the
limit is not specified there), so the meter flags a repository well before that point.

The meter lives in the process (one Streamlit app = one process) and counts attempts, including
conflicts, because a retried write is one more request. Writes made by another app or by hand are not
seen. The clock is injected; nothing here reads the OS clock.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass

from .clock import Clock

WINDOW_SECONDS = 3600
WARN_AT = 300  # writes per hour in one repository: time to move a business out
LIMIT_AT = 400  # recommended ceiling: leaves a margin under GitHub's ~500/hour
_MAX_EVENTS = 5000  # memory bound: a runaway loop cannot grow the list forever


@dataclass(frozen=True)
class WriteStats:
    """What one repository did in the last hour."""

    repo: str
    total: int
    by_path: dict[str, int]
    level: str  # "ok" | "warn" | "limit"


def level_for(count: int) -> str:
    if count >= LIMIT_AT:
        return "limit"
    if count >= WARN_AT:
        return "warn"
    return "ok"


class WriteMeter:
    def __init__(self, clock: Clock, window_seconds: int = WINDOW_SECONDS) -> None:
        self._clock = clock
        self._window = window_seconds
        self._events: deque[tuple[float, str, str]] = deque(maxlen=_MAX_EVENTS)
        self._lock = threading.Lock()

    def _now(self) -> float:
        return self._clock().timestamp()

    def _prune(self, now: float) -> None:
        cutoff = now - self._window
        while self._events and self._events[0][0] <= cutoff:
            self._events.popleft()

    def record(self, repo: str, path: str) -> None:
        now = self._now()
        with self._lock:
            self._prune(now)
            self._events.append((now, repo, path))

    def stats(self) -> list[WriteStats]:
        """One entry per repository written in the last hour, busiest first."""
        now = self._now()
        with self._lock:
            self._prune(now)
            events = list(self._events)
        repos: dict[str, dict[str, int]] = {}
        for _, repo, path in events:
            paths = repos.setdefault(repo, {})
            paths[path] = paths.get(path, 0) + 1
        out: list[WriteStats] = []
        for repo, paths in repos.items():
            total = sum(paths.values())
            busiest_first = dict(sorted(paths.items(), key=lambda p: -p[1]))
            out.append(WriteStats(repo, total, busiest_first, level_for(total)))
        out.sort(key=lambda s: -s.total)
        return out

    def last_hour(self, repo: str | None = None) -> int:
        return sum(s.total for s in self.stats() if repo is None or s.repo == repo)
