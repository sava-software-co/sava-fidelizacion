"""Pure loyalty rules: which stamps count, who earns a stamp, expiry boundaries."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta

from .models import LoyaltyRule, Stamp


def expires_at(stamp: Stamp, rule: LoyaltyRule) -> datetime | None:
    if rule.stamp_expiry_days is None:
        return None
    return stamp.created_at + timedelta(days=rule.stamp_expiry_days)


def is_expired(stamp: Stamp, rule: LoyaltyRule, now: datetime) -> bool:
    """A stamp is expired once its age reaches ``stamp_expiry_days`` (boundary is expired)."""
    limit = expires_at(stamp, rule)
    return limit is not None and now >= limit


def valid_stamps(
    stamps: Iterable[Stamp], rule: LoyaltyRule, now: datetime, consumed_ids: set[str]
) -> list[Stamp]:
    """Stamps that count toward the next reward, oldest first (FIFO order)."""
    result = [
        s
        for s in stamps
        if s.id not in consumed_ids
        and not is_expired(s, rule, now)
        and (rule.carry_over or s.rule_id == rule.id)
    ]
    return sorted(result, key=lambda s: (s.created_at, s.id))


def meets_minimum_purchase(rule: LoyaltyRule, amount_cop: int | None) -> bool:
    if rule.rule_type == "visit":
        return True
    return (
        amount_cop is not None
        and rule.min_purchase_cop is not None
        and (amount_cop >= rule.min_purchase_cop)
    )


def next_allowed_at(last_stamp_at: datetime | None, rule: LoyaltyRule) -> datetime | None:
    """Earliest instant at which a new stamp is allowed (anti-abuse window)."""
    if last_stamp_at is None:
        return None
    return last_stamp_at + timedelta(hours=rule.min_hours_between_stamps)


def is_too_soon(last_stamp_at: datetime | None, rule: LoyaltyRule, now: datetime) -> bool:
    allowed = next_allowed_at(last_stamp_at, rule)
    return allowed is not None and now < allowed
