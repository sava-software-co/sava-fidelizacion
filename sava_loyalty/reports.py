"""Reports as pure functions over DataFrames (timestamps are UTC-aware, cuts are Bogota)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta

import pandas as pd

from .clock import BOGOTA
from .models import Customer, Redemption, Stamp

STAMP_COLS = ["id", "customer_id", "rule_id", "created_at", "amount_cop", "staff_label"]
CUSTOMER_COLS = ["id", "name", "phone_e164", "created_at", "data_consent"]
REDEMPTION_COLS = ["id", "customer_id", "rule_id", "created_at", "stamps_consumed"]


def _frame(rows: Iterable[object], cols: list[str], dicts: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(dicts, columns=cols)
    if "created_at" in df.columns:
        df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
    return df


def stamps_df(stamps: Iterable[Stamp]) -> pd.DataFrame:
    items = list(stamps)
    return _frame(items, STAMP_COLS, [{c: s.to_row()[c] for c in STAMP_COLS} for s in items])


def customers_df(customers: Iterable[Customer]) -> pd.DataFrame:
    items = list(customers)
    return _frame(
        items, CUSTOMER_COLS, [{c: c_.to_row()[c] for c in CUSTOMER_COLS} for c_ in items]
    )


def redemptions_df(redemptions: Iterable[Redemption]) -> pd.DataFrame:
    items = list(redemptions)
    return _frame(
        items, REDEMPTION_COLS, [{c: r.to_row()[c] for c in REDEMPTION_COLS} for r in items]
    )


def stamps_per_period(stamps: pd.DataFrame, freq: str = "D") -> pd.DataFrame:
    """Stamps per Bogota day (``"D"``) or Monday-start week (``"W"``); empty periods count 0."""
    if freq not in {"D", "W"}:
        raise ValueError("freq must be 'D' or 'W'.")
    if stamps.empty:
        return pd.DataFrame(
            {"period": pd.Series(dtype="datetime64[ns]"), "stamps": pd.Series(dtype=int)}
        )
    local = stamps["created_at"].dt.tz_convert(BOGOTA).dt.tz_localize(None)
    period = local.dt.normalize() if freq == "D" else local.dt.to_period("W-SUN").dt.start_time
    counts = period.value_counts().sort_index()
    full = pd.date_range(counts.index.min(), counts.index.max(), freq="D" if freq == "D" else "7D")
    counts = counts.reindex(full, fill_value=0)
    return pd.DataFrame({"period": counts.index, "stamps": counts.to_numpy().astype(int)})


def active_customers(stamps: pd.DataFrame, now: datetime, days: int = 30) -> int:
    """Customers with at least one stamp in the last ``days`` days."""
    if stamps.empty:
        return 0
    recent = stamps[stamps["created_at"] > pd.Timestamp(now - timedelta(days=days))]
    return int(recent["customer_id"].nunique())


def redemptions_count(redemptions: pd.DataFrame) -> int:
    return int(len(redemptions))


def repeat_visit_rate(stamps: pd.DataFrame) -> float:
    """Share (0..1) of customers with at least one stamp who have two or more."""
    if stamps.empty:
        return 0.0
    per_customer = stamps.groupby("customer_id").size()
    return float((per_customer >= 2).sum() / len(per_customer))


def top_customers(stamps: pd.DataFrame, customers: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Customers ranked by total stamps (ties broken by name)."""
    if stamps.empty:
        return pd.DataFrame(columns=["name", "stamps"])
    counts = stamps.groupby("customer_id").size().rename("stamps").reset_index()
    merged = counts.merge(
        customers[["id", "name"]], left_on="customer_id", right_on="id", how="left"
    )
    merged["name"] = merged["name"].fillna("(desconocido)")
    merged = merged.sort_values(["stamps", "name"], ascending=[False, True]).head(n)
    return merged[["name", "stamps"]].reset_index(drop=True)
