"""Time helpers. All business timestamps are timezone-aware; day cuts use America/Bogota."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

BOGOTA = ZoneInfo("America/Bogota")

Clock = Callable[[], datetime]


def system_clock() -> datetime:
    """Return the current instant as an aware UTC datetime (the only place that reads the OS clock)."""
    return datetime.now(UTC)


def ensure_aware(value: datetime) -> datetime:
    """Reject naive datetimes: they are ambiguous and forbidden in this codebase."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Naive datetimes are not allowed; use a timezone-aware datetime.")
    return value


def to_iso(value: datetime) -> str:
    """Serialize as ISO-8601 in UTC with explicit offset."""
    return ensure_aware(value).astimezone(UTC).isoformat()


def from_iso(text: str) -> datetime:
    """Parse an ISO-8601 string; must carry an offset."""
    return ensure_aware(datetime.fromisoformat(text)).astimezone(UTC)


def to_bogota(value: datetime) -> datetime:
    return ensure_aware(value).astimezone(BOGOTA)


def bogota_date(value: datetime) -> date:
    return to_bogota(value).date()


def format_bogota(value: datetime) -> str:
    """Human format for the UI, e.g. ``18/12/2026 3:05 p. m.``."""
    local = to_bogota(value)
    hour12 = local.hour % 12 or 12
    suffix = "a. m." if local.hour < 12 else "p. m."
    return f"{local:%d/%m/%Y} {hour12}:{local:%M} {suffix}"
