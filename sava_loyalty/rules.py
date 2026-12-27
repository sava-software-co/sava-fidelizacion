"""Pure loyalty rules: which stamps count, who earns a stamp, expiry boundaries."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta

from .models import LoyaltyRule, Redemption, Stamp
from .points import PointsBalance, points_for, replay_balance
from .stamp_value import purchase_points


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
    if rule.is_points:
        return (
            amount_cop is not None
            and points_for(amount_cop, rule.cop_per_point or 0) >= 1
            and (rule.min_purchase_cop is None or amount_cop >= rule.min_purchase_cop)
        )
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


def points_earned(rule: LoyaltyRule, amount_cop: int | None) -> int:
    """Points a purchase earns under ``rule`` (0 for stamp rules, which count stamps instead)."""
    if rule.is_stamp_value:
        return purchase_points(
            amount_cop,
            cop_per_point=rule.cop_per_point or 0,
            stamp_value_cop=rule.stamp_value_cop or 0,
            max_stamps=rule.max_stamps_per_purchase,
        )
    if rule.is_points:
        return points_for(amount_cop, rule.cop_per_point or 0)
    return 0


def eligible_point_stamps(stamps: Iterable[Stamp], rule: LoyaltyRule) -> list[Stamp]:
    """Stamps whose points count for ``rule`` (same version unless carry-over is on)."""
    return [s for s in stamps if s.points > 0 and (rule.carry_over or s.rule_id == rule.id)]


def legacy_stamps(
    stamps: Iterable[Stamp], redemptions: Iterable[Redemption], rule: LoyaltyRule
) -> list[Stamp]:
    """Stamps earned under an earlier stamps rule (no points) that no reward used yet.

    When a business moves to stamps worth the purchase value, each of them keeps its value: one
    stamp = ``rule.points_per_stamp`` points, from the day it was earned (so expiry still counts
    from then). They only count when carry-over is on, like any earlier version.
    """
    consumed = {sid for r in redemptions for sid in r.stamp_id_list}
    return [
        s
        for s in stamps
        if s.points == 0 and s.id not in consumed and (rule.carry_over or s.rule_id == rule.id)
    ]


def points_balance_of(
    stamps: Iterable[Stamp],
    redemptions: Iterable[Redemption],
    rule: LoyaltyRule,
    now: datetime,
) -> PointsBalance:
    """Points balance of one customer under ``rule`` (shared by services, reminders, reports)."""
    stamps = list(stamps)
    redemptions = list(redemptions)
    earned = [(s.created_at, s.id, s.points) for s in eligible_point_stamps(stamps, rule)]
    if rule.is_stamp_value:
        earned += [
            (s.created_at, s.id, rule.points_per_stamp)
            for s in legacy_stamps(stamps, redemptions, rule)
        ]
    spent = [(r.created_at, r.id, r.points_consumed) for r in redemptions if r.points_consumed > 0]
    return replay_balance(earned, spent, now, rule.stamp_expiry_days)
