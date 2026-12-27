"""Bounded retry with exponential backoff for short network hiccups (pure, no Streamlit).

Only *transient* failures are retried: GitHub answering 500/502/503/504, a timeout or a dropped
connection. Everything else (bad token, conflict, not found) goes straight back to the caller,
so a real problem is never hidden behind a retry loop.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")

TRANSIENT_STATUS = frozenset({500, 502, 503, 504})
DEFAULT_ATTEMPTS = 3
BASE_DELAY = 0.4  # seconds; doubles each time (0.4, 0.8, ...) with a random share
MAX_DELAY = 4.0


def delay_for(attempt: int, *, base: float = BASE_DELAY, jitter: float = 1.0) -> float:
    """Wait before retry number ``attempt + 1``: ``base * 2**attempt``, scaled by 50-100 %.

    ``jitter`` is a number in [0, 1] (random in production) so several sessions that failed at the
    same moment do not all retry in lockstep. The wait never passes ``MAX_DELAY``.
    """
    share = 0.5 + max(0.0, min(jitter, 1.0)) / 2
    return min(MAX_DELAY, base * (2 ** max(attempt, 0)) * share)


def retry_call(
    fn: Callable[[], T],
    *,
    is_transient: Callable[[BaseException], bool],
    attempts: int = DEFAULT_ATTEMPTS,
    sleep: Callable[[float], None] = time.sleep,
    jitter: Callable[[], float] = random.random,
) -> T:
    """Call ``fn``; on a transient error wait a little and try again, at most ``attempts`` times.

    The last error is raised unchanged when every attempt failed. Non-transient errors are raised
    at once, without waiting.
    """
    tries = max(1, int(attempts))
    for attempt in range(tries):
        try:
            return fn()
        except Exception as exc:
            if not is_transient(exc) or attempt == tries - 1:
                raise
            sleep(delay_for(attempt, jitter=jitter()))
    raise AssertionError("unreachable")  # pragma: no cover - the loop returns or raises
