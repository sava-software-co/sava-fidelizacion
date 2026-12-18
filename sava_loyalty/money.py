"""Money is always integer COP. Display format: ``$50.000``."""

from __future__ import annotations


def format_cop(amount: int) -> str:
    """Format integer COP with dot thousands separators and no decimals."""
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError("COP amounts must be int, never float or bool.")
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,}".replace(",", ".")
