"""Customer-retention reports (pure functions; day and month cuts use America/Bogota).

Answers three questions for the business owner:

* How often do customers come back? (``return_stats``, ``frequency_buckets``, ``monthly_visitors``)
* Who stopped coming? (``lapsed_customers``)
* How many redeem the reward? (``redemption_stats``)

DataFrames come from ``reports.stamps_df`` / ``reports.customers_df`` (``created_at`` UTC-aware).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from .clock import BOGOTA, bogota_date
from .models import Customer, LoyaltyRule, Redemption, Stamp
from .rules import points_balance_of, valid_stamps

DEFAULT_LAPSE_DAYS = 30
MIN_LAPSE_DAYS = 14
FREQUENCY_BUCKETS: tuple[tuple[str, float], ...] = (
    ("Cada semana o menos", 7),
    ("Cada 2 semanas", 15),
    ("Cada mes", 31),
    ("Más de un mes", float("inf")),
)
LAPSED_COLS = ["customer_id", "name", "phone_e164", "last_visit", "days_since", "stamps"]


@dataclass(frozen=True)
class ReturnStats:
    customers_with_stamps: int
    returning_customers: int
    median_days_between_visits: int | None

    @property
    def return_rate(self) -> float:
        """Share (0..1) of customers with a stamp who came back at least once more."""
        if self.customers_with_stamps == 0:
            return 0.0
        return self.returning_customers / self.customers_with_stamps


@dataclass(frozen=True)
class RedemptionStats:
    rewards_redeemed: int
    customers_redeemed: int
    rewards_pending: int
    customers_pending: int

    @property
    def rewards_earned(self) -> int:
        return self.rewards_redeemed + self.rewards_pending

    @property
    def redemption_rate(self) -> float | None:
        """Share (0..1) of earned rewards already redeemed; ``None`` when none was earned."""
        if self.rewards_earned == 0:
            return None
        return self.rewards_redeemed / self.rewards_earned


def _local_days(stamps: pd.DataFrame) -> pd.DataFrame:
    """One row per customer and Bogota calendar day with at least one stamp."""
    local = stamps["created_at"].dt.tz_convert(BOGOTA).dt.tz_localize(None).dt.normalize()
    days = pd.DataFrame({"customer_id": stamps["customer_id"], "day": local})
    return days.drop_duplicates().sort_values(["customer_id", "day"])


def visit_gaps(stamps: pd.DataFrame) -> pd.Series:
    """Days between consecutive visits of the same customer (two stamps on one day = one visit)."""
    if stamps.empty:
        return pd.Series(dtype=int)
    days = _local_days(stamps)
    gaps = days.groupby("customer_id")["day"].diff().dropna().dt.days
    return gaps.astype(int).reset_index(drop=True)


def return_stats(stamps: pd.DataFrame) -> ReturnStats:
    if stamps.empty:
        return ReturnStats(0, 0, None)
    days = _local_days(stamps)
    visits = days.groupby("customer_id").size()
    gaps = visit_gaps(stamps)
    median = int(round(float(gaps.median()))) if not gaps.empty else None
    return ReturnStats(
        customers_with_stamps=int(len(visits)),
        returning_customers=int((visits >= 2).sum()),
        median_days_between_visits=median,
    )


def frequency_buckets(stamps: pd.DataFrame) -> pd.DataFrame:
    """Customers grouped by their usual time between visits (median gap). Every bucket appears."""
    labels = [label for label, _ in FREQUENCY_BUCKETS]
    counts = dict.fromkeys(labels, 0)
    if not stamps.empty:
        days = _local_days(stamps)
        per_customer = (
            days.groupby("customer_id")["day"].diff().dropna().dt.days.groupby(days["customer_id"])
        )
        for median in per_customer.median():
            label = next(lb for lb, limit in FREQUENCY_BUCKETS if median <= limit)
            counts[label] += 1
    return pd.DataFrame({"bucket": labels, "customers": [counts[lb] for lb in labels]})


def monthly_visitors(stamps: pd.DataFrame) -> pd.DataFrame:
    """Per Bogota month: customers visiting for the first time vs customers coming back."""
    cols = ["month", "new", "returning"]
    if stamps.empty:
        return pd.DataFrame(columns=cols)
    days = _local_days(stamps)
    days["month"] = days["day"].dt.to_period("M").dt.start_time
    first_month = days.groupby("customer_id")["month"].transform("min")
    days["is_new"] = days["month"] == first_month
    per_month = days.drop_duplicates(["customer_id", "month"])
    grouped = per_month.groupby("month")["is_new"]
    out = pd.DataFrame(
        {
            "new": grouped.sum().astype(int),
            "returning": grouped.apply(lambda s: int((~s).sum())).astype(int),
        }
    )
    full = pd.date_range(out.index.min(), out.index.max(), freq="MS")
    out = out.reindex(full, fill_value=0)
    out.index.name = "month"
    return out.reset_index()[cols]


def suggested_lapse_days(stamps: pd.DataFrame) -> int:
    """Days without a visit after which a customer counts as "stopped coming".

    Twice the usual time between visits (at least ``MIN_LAPSE_DAYS``); ``DEFAULT_LAPSE_DAYS``
    when there is not enough history.
    """
    median = return_stats(stamps).median_days_between_visits
    if median is None:
        return DEFAULT_LAPSE_DAYS
    return max(MIN_LAPSE_DAYS, 2 * median)


def lapsed_customers(
    stamps: pd.DataFrame, customers: pd.DataFrame, now: datetime, days: int
) -> pd.DataFrame:
    """Customers whose last visit was ``days`` or more Bogota days ago, most loyal first."""
    if days < 1:
        raise ValueError("days debe ser al menos 1.")
    if stamps.empty:
        return pd.DataFrame(columns=LAPSED_COLS)
    per_customer = stamps.groupby("customer_id").agg(
        last_visit=("created_at", "max"), stamps=("id", "size")
    )
    today = bogota_date(now)
    per_customer["days_since"] = [
        (today - bogota_date(ts.to_pydatetime())).days for ts in per_customer["last_visit"]
    ]
    lapsed = per_customer[per_customer["days_since"] >= days].reset_index()
    merged = lapsed.merge(
        customers[["id", "name", "phone_e164"]],
        left_on="customer_id",
        right_on="id",
        how="inner",
    )
    merged = merged.sort_values(["stamps", "days_since", "name"], ascending=[False, True, True])
    merged["stamps"] = merged["stamps"].astype(int)
    merged["days_since"] = merged["days_since"].astype(int)
    return merged[LAPSED_COLS].reset_index(drop=True)


def customers_without_stamps(customers: pd.DataFrame, stamps: pd.DataFrame) -> int:
    """Registered customers who never got a stamp."""
    if customers.empty:
        return 0
    stamped = set(stamps["customer_id"]) if not stamps.empty else set()
    return int((~customers["id"].isin(stamped)).sum())


def redemption_stats(
    customers: Iterable[Customer],
    stamps: Iterable[Stamp],
    redemptions: Iterable[Redemption],
    rule: LoyaltyRule | None,
    now: datetime,
) -> RedemptionStats:
    """Rewards already redeemed vs rewards earned but not yet claimed."""
    redemption_list = list(redemptions)
    redeemed_by = {r.customer_id for r in redemption_list}
    pending = 0
    customers_pending = 0
    if rule is not None:
        stamps_by_customer: dict[str, list[Stamp]] = {}
        for s in stamps:
            stamps_by_customer.setdefault(s.customer_id, []).append(s)
        consumed: dict[str, set[str]] = {}
        for r in redemption_list:
            consumed.setdefault(r.customer_id, set()).update(r.stamp_id_list)
        redemptions_by: dict[str, list[Redemption]] = {}
        for r in redemption_list:
            redemptions_by.setdefault(r.customer_id, []).append(r)
        for customer in customers:
            if rule.is_points:
                bal = points_balance_of(
                    stamps_by_customer.get(customer.id, []),
                    redemptions_by.get(customer.id, []),
                    rule,
                    now,
                )
                available = bal.balance // rule.stamps_required
                pending += available
                customers_pending += 1 if available else 0
                continue
            valid = valid_stamps(
                stamps_by_customer.get(customer.id, []),
                rule,
                now,
                consumed.get(customer.id, set()),
            )
            available = len(valid) // rule.stamps_required
            pending += available
            customers_pending += 1 if available else 0
    return RedemptionStats(
        rewards_redeemed=len(redemption_list),
        customers_redeemed=len(redeemed_by),
        rewards_pending=pending,
        customers_pending=customers_pending,
    )
