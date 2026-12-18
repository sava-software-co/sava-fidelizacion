from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from sava_loyalty import reports, retention
from sava_loyalty.models import Customer, LoyaltyRule, Redemption, Stamp

NOW = datetime(2026, 12, 18, 17, 0, tzinfo=UTC)  # 12:00 in Bogota


def stamp(sid: str, cid: str, when: datetime) -> Stamp:
    return Stamp(id=sid, customer_id=cid, rule_id="r1", created_at=when, auth_code_id="a")


def visits(cid: str, ages_days: list[int]) -> list[Stamp]:
    return [stamp(f"{cid}_{i}", cid, NOW - timedelta(days=a)) for i, a in enumerate(ages_days)]


def people(*specs: tuple[str, str]) -> list[Customer]:
    return [
        Customer(
            id=cid,
            name=name,
            phone_e164=f"+57300000000{i}",
            created_at=NOW - timedelta(days=400),
            data_consent=True,
            consent_at=NOW - timedelta(days=400),
        )
        for i, (cid, name) in enumerate(specs)
    ]


RULE = LoyaltyRule(
    id="r1",
    business_id="b1",
    version=1,
    created_at=NOW - timedelta(days=400),
    rule_type="visit",
    stamps_required=3,
    reward_description="Café gratis",
    stamp_expiry_days=None,
)


def test_empty_inputs() -> None:
    empty = reports.stamps_df([])
    assert retention.visit_gaps(empty).empty
    stats = retention.return_stats(empty)
    assert stats == retention.ReturnStats(0, 0, None)
    assert stats.return_rate == 0.0
    assert retention.frequency_buckets(empty)["customers"].tolist() == [0, 0, 0, 0]
    assert retention.monthly_visitors(empty).empty
    assert retention.suggested_lapse_days(empty) == retention.DEFAULT_LAPSE_DAYS
    assert retention.lapsed_customers(empty, reports.customers_df([]), NOW, 30).empty
    assert retention.customers_without_stamps(reports.customers_df([]), empty) == 0


def test_two_stamps_same_bogota_day_count_as_one_visit() -> None:
    # 02:00 UTC on the 12th is 21:00 on the 11th in Bogota: same day as 15:00 UTC on the 11th.
    stamps = reports.stamps_df(
        [
            stamp("a", "c1", datetime(2026, 12, 11, 15, 0, tzinfo=UTC)),
            stamp("b", "c1", datetime(2026, 12, 12, 2, 0, tzinfo=UTC)),
            stamp("c", "c1", datetime(2026, 12, 18, 15, 0, tzinfo=UTC)),
        ]
    )
    assert retention.visit_gaps(stamps).tolist() == [7]


def test_return_stats_median_and_rate() -> None:
    stamps = reports.stamps_df(
        visits("c1", [30, 20, 10]) + visits("c2", [40, 36]) + visits("c3", [5])
    )
    stats = retention.return_stats(stamps)
    assert stats.customers_with_stamps == 3
    assert stats.returning_customers == 2
    assert stats.median_days_between_visits == 10  # gaps 10, 10, 4
    assert stats.return_rate == pytest.approx(2 / 3)


def test_frequency_buckets_use_each_customers_median_gap() -> None:
    stamps = reports.stamps_df(
        visits("weekly", [21, 14, 7])
        + visits("biweekly", [30, 18])
        + visits("monthly", [60, 35])
        + visits("rare", [200, 100])
        + visits("once", [3])
    )
    out = retention.frequency_buckets(stamps)
    assert out["bucket"].tolist() == [b for b, _ in retention.FREQUENCY_BUCKETS]
    assert out["customers"].tolist() == [1, 1, 1, 1]


def test_monthly_visitors_splits_new_and_returning_and_fills_gaps() -> None:
    stamps = reports.stamps_df(
        [
            stamp("1", "c1", datetime(2026, 9, 10, 15, tzinfo=UTC)),
            stamp("2", "c1", datetime(2026, 11, 5, 15, tzinfo=UTC)),
            stamp("3", "c2", datetime(2026, 11, 6, 15, tzinfo=UTC)),
            stamp("4", "c2", datetime(2026, 11, 20, 15, tzinfo=UTC)),
            # 01:00 UTC on Dec 1 is still Nov 30 in Bogota.
            stamp("5", "c3", datetime(2026, 12, 1, 1, tzinfo=UTC)),
        ]
    )
    out = retention.monthly_visitors(stamps)
    assert out["month"].dt.strftime("%Y-%m").tolist() == ["2026-09", "2026-10", "2026-11"]
    assert out["new"].tolist() == [1, 0, 2]
    assert out["returning"].tolist() == [0, 0, 1]


def test_suggested_lapse_days_is_twice_the_usual_gap_with_a_floor() -> None:
    weekly = reports.stamps_df(visits("c1", [15, 10, 5]))  # gap 5 -> floor 14
    assert retention.suggested_lapse_days(weekly) == retention.MIN_LAPSE_DAYS
    monthly = reports.stamps_df(visits("c1", [60, 40, 20]))  # gap 20 -> 40
    assert retention.suggested_lapse_days(monthly) == 40
    single = reports.stamps_df(visits("c1", [3]))
    assert retention.suggested_lapse_days(single) == retention.DEFAULT_LAPSE_DAYS


def test_lapsed_customers_most_loyal_first() -> None:
    customers = reports.customers_df(
        people(("c1", "Ana"), ("c2", "Beto"), ("c3", "Caro"), ("c4", "Dani"))
    )
    stamps = reports.stamps_df(
        visits("c1", [90, 80, 70, 45])  # 4 stamps, last 45 days ago
        + visits("c2", [40])  # 1 stamp, 40 days ago
        + visits("c3", [100, 5])  # came recently: not lapsed
        + visits("c4", [70, 60, 50, 31])  # 4 stamps, last 31 days ago
    )
    out = retention.lapsed_customers(stamps, customers, NOW, 30)
    assert out.columns.tolist() == retention.LAPSED_COLS
    assert out["name"].tolist() == ["Dani", "Ana", "Beto"]
    assert out["days_since"].tolist() == [31, 45, 40]
    assert out["stamps"].tolist() == [4, 4, 1]


def test_lapsed_uses_bogota_calendar_days() -> None:
    customers = reports.customers_df(people(("c1", "Ana")))
    # 04:00 UTC on Dec 18 is 23:00 on Dec 17 in Bogota: one Bogota day ago at NOW.
    stamps = reports.stamps_df([stamp("a", "c1", datetime(2026, 12, 18, 4, tzinfo=UTC))])
    assert retention.lapsed_customers(stamps, customers, NOW, 1)["days_since"].tolist() == [1]


def test_lapsed_rejects_bad_threshold() -> None:
    with pytest.raises(ValueError):
        retention.lapsed_customers(reports.stamps_df([]), reports.customers_df([]), NOW, 0)


def test_lapsed_skips_stamps_of_unknown_customers() -> None:
    customers = reports.customers_df(people(("c1", "Ana")))
    stamps = reports.stamps_df(visits("ghost", [50]) + visits("c1", [50]))
    assert retention.lapsed_customers(stamps, customers, NOW, 30)["name"].tolist() == ["Ana"]


def test_customers_without_stamps() -> None:
    customers = reports.customers_df(people(("c1", "Ana"), ("c2", "Beto"), ("c3", "Caro")))
    stamps = reports.stamps_df(visits("c1", [3]))
    assert retention.customers_without_stamps(customers, stamps) == 2
    assert retention.customers_without_stamps(customers, reports.stamps_df([])) == 3


def test_redemption_stats_counts_redeemed_and_pending() -> None:
    customers = people(("c1", "Ana"), ("c2", "Beto"), ("c3", "Caro"))
    s1 = visits("c1", [9, 8, 7, 6, 5, 4])  # 6 stamps, 3 redeemed -> 1 pending reward
    s2 = visits("c2", [9, 8, 7, 6, 5, 4, 3])  # 7 stamps, none redeemed -> 2 pending
    s3 = visits("c3", [2])
    red = Redemption(
        id="r",
        customer_id="c1",
        rule_id="r1",
        created_at=NOW - timedelta(days=5),
        stamps_consumed=3,
        stamp_ids=";".join(s.id for s in s1[:3]),
    )
    stats = retention.redemption_stats(customers, s1 + s2 + s3, [red], RULE, NOW)
    assert stats.rewards_redeemed == 1
    assert stats.customers_redeemed == 1
    assert stats.rewards_pending == 3
    assert stats.customers_pending == 2
    assert stats.rewards_earned == 4
    assert stats.redemption_rate == pytest.approx(0.25)


def test_redemption_stats_without_rule_or_rewards() -> None:
    stats = retention.redemption_stats([], [], [], None, NOW)
    assert stats.rewards_earned == 0
    assert stats.redemption_rate is None


def test_frames_are_pandas() -> None:
    assert isinstance(retention.monthly_visitors(reports.stamps_df(visits("c", [1]))), pd.DataFrame)
