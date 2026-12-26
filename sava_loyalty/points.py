"""Points per purchase with tiered rewards (pure logic, no Streamlit).

A points rule turns every purchase into points (``amount_cop // cop_per_point``) and offers two or
three rewards ("tiers") at increasing costs, so the customer can take a small reward soon or save up
for a bigger one. Balances are replayed from the history (stamps that carry points and redemptions
that spend them), oldest points first, so nothing is stored that could drift out of sync.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from .sanitize import clean_text

MAX_TIERS = 3
MAX_TIER_POINTS = 100_000
MAX_COP_PER_POINT = 1_000_000
_SEP_TIER = ";"
_SEP_FIELD = "|"


@dataclass(frozen=True)
class Tier:
    points: int
    reward: str


@dataclass(frozen=True)
class TierProgress:
    tier: Tier
    missing: int
    ready: bool
    percent: int


@dataclass(frozen=True)
class PointsBalance:
    balance: int
    next_expiry: datetime | None
    expiring: tuple[tuple[int, datetime], ...] = ()  # (points, when) of lots still alive


def _clean_reward(text: str) -> str:
    return clean_text(text.replace(_SEP_FIELD, " ").replace(_SEP_TIER, " "), max_len=80)


def make_tiers(pairs: Iterable[tuple[int, str]]) -> tuple[Tier, ...]:
    """Validate and build the tiers. Empty rewards are skipped; costs must go up strictly."""
    tiers: list[Tier] = []
    for points, reward in pairs:
        text = _clean_reward(reward or "")
        if not text:
            continue
        if isinstance(points, bool) or not isinstance(points, int):
            raise ValueError("Los puntos de cada premio deben ser un número entero.")
        if not 1 <= points <= MAX_TIER_POINTS:
            raise ValueError(f"Cada premio debe costar entre 1 y {MAX_TIER_POINTS:,} puntos.")
        tiers.append(Tier(points, text))
    if not tiers:
        raise ValueError("Escribe al menos un premio.")
    if len(tiers) > MAX_TIERS:
        raise ValueError(f"Máximo {MAX_TIERS} premios.")
    costs = [t.points for t in tiers]
    if costs != sorted(set(costs)):
        raise ValueError("Ordena los premios del más barato al más caro, con puntos distintos.")
    return tuple(tiers)


def format_tiers(tiers: Iterable[Tier]) -> str:
    return _SEP_TIER.join(f"{t.points}{_SEP_FIELD}{t.reward}" for t in tiers)


def parse_tiers(text: str) -> tuple[Tier, ...]:
    """``"50|Café;120|Almuerzo"`` -> tiers (validated). Raises ``ValueError`` when malformed."""
    pairs: list[tuple[int, str]] = []
    for chunk in (text or "").split(_SEP_TIER):
        if not chunk.strip():
            continue
        cost, _, reward = chunk.partition(_SEP_FIELD)
        try:
            points = int(cost.strip())
        except ValueError as exc:
            raise ValueError("Premios mal escritos.") from exc
        pairs.append((points, reward))
    return make_tiers(pairs)


def points_for(amount_cop: int | None, cop_per_point: int) -> int:
    """Whole points a purchase earns. Money stays integer COP; fractions of a point are dropped."""
    if amount_cop is None or amount_cop <= 0 or cop_per_point <= 0:
        return 0
    return amount_cop // cop_per_point


@dataclass
class _Lot:
    created_at: datetime
    expires_at: datetime | None
    left: int

    def alive(self, at: datetime) -> bool:
        return self.left > 0 and (self.expires_at is None or at < self.expires_at)


def replay_balance(
    earned: Iterable[tuple[datetime, str, int]],
    spent: Iterable[tuple[datetime, str, int]],
    now: datetime,
    expiry_days: int | None,
) -> PointsBalance:
    """Balance at ``now`` from ``(when, id, points)`` earned and spent, oldest points spent first.

    Points expire ``expiry_days`` after they were earned (the boundary instant counts as expired).
    A redemption only spends points that were alive at its own time.
    """
    life = timedelta(days=expiry_days) if expiry_days else None
    lots = [
        _Lot(when, when + life if life else None, pts)
        for when, _, pts in sorted(earned, key=lambda e: (e[0], e[1]))
        if pts > 0
    ]
    for when, _, cost in sorted(spent, key=lambda s: (s[0], s[1])):
        due = cost
        for lot in lots:
            if due <= 0:
                break
            if lot.created_at <= when and lot.alive(when):
                take = min(lot.left, due)
                lot.left -= take
                due -= take
    alive = [lot for lot in lots if lot.alive(now)]
    expiring = tuple((lot.left, lot.expires_at) for lot in alive if lot.expires_at is not None)
    return PointsBalance(
        balance=sum(lot.left for lot in alive),
        next_expiry=min((when for _, when in expiring), default=None),
        expiring=expiring,
    )


def tier_progress(balance: int, tiers: Iterable[Tier]) -> tuple[TierProgress, ...]:
    """How far the customer is from each reward."""
    out = []
    for tier in tiers:
        missing = max(tier.points - balance, 0)
        out.append(
            TierProgress(
                tier=tier,
                missing=missing,
                ready=missing == 0,
                percent=min(100, round(balance * 100 / tier.points)),
            )
        )
    return tuple(out)


def almost_there(balance: int, tiers: Iterable[Tier]) -> bool:
    """True when the next reward is within a fifth of its cost (used for friendly reminders)."""
    for tier in tiers:
        if balance < tier.points:
            return tier.points - balance <= max(1, tier.points // 5)
    return False


def expiring_within(balance: PointsBalance, horizon: datetime) -> tuple[int, datetime | None]:
    """Points that expire on or before ``horizon`` and the earliest of those dates."""
    soon = [(pts, when) for pts, when in balance.expiring if when <= horizon]
    return sum(p for p, _ in soon), min((w for _, w in soon), default=None)
