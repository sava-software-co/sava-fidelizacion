"""Cards that stay open when the customer reloads the page (pure logic, clock injected).

A phone often reloads the page by itself after switching to another app. The browser keeps only a
random token in a cookie: never the phone or the name. Which card it opens is known only by this
server, for a short time, and it is forgotten at once with «Consultar otro número».
"""

from __future__ import annotations

import secrets
import threading
from collections import OrderedDict
from datetime import datetime, timedelta

CARD_MINUTES = 30
MAX_OPEN_CARDS = 5000
CARD_ROLE = "cliente"  # names the cookie, next to the staff ones


class OpenCards:
    def __init__(self, minutes: int = CARD_MINUTES, limit: int = MAX_OPEN_CARDS) -> None:
        self._life = timedelta(minutes=minutes)
        self._limit = limit
        self._cards: OrderedDict[str, tuple[str, str, datetime]] = OrderedDict()
        self._lock = threading.Lock()  # every browser session runs in its own thread

    def open(self, slug: str, phone: str, now: datetime) -> str:
        """Remember the card and return the token for the browser."""
        token = f"c.{secrets.token_urlsafe(32)}"
        with self._lock:
            self._cards[token] = (slug, phone, now + self._life)
            while len(self._cards) > self._limit:
                self._cards.popitem(last=False)
        return token

    def phone(self, slug: str, token: str | None, now: datetime) -> str | None:
        """Phone of an open card of this business, or ``None`` (unknown, expired, other business)."""
        if not token:
            return None
        with self._lock:
            found = self._cards.get(token)
            if found is None or found[0] != slug:
                return None
            if now >= found[2]:
                del self._cards[token]
                return None
            return found[1]

    def close(self, token: str | None) -> None:
        with self._lock:
            self._cards.pop(token or "", None)
