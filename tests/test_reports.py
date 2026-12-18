from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd

from sava_loyalty import reports
from sava_loyalty.models import Customer, Redemption, Stamp

NOW = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)


def st(i: int, cust: str, when: datetime) -> Stamp:
    return Stamp(id=f"s{i}", customer_id=cust, rule_id="r", created_at=when, auth_code_id="a")


def customers() -> pd.DataFrame:
    rows = [
        Customer(id=c, name=n, phone_e164=p, created_at=NOW, data_consent=True, consent_at=NOW)
        for c, n, p in [
            ("c1", "Ana", "+573000000001"),
            ("c2", "Beto", "+573000000002"),
            ("c3", "Caro", "+573000000003"),
        ]
    ]
    return reports.customers_df(rows)


def test_stamps_per_day_uses_bogota_cut_and_fills_gaps() -> None:
    # 02:00 UTC on the 12th is 21:00 on the 11th in Bogota.
    stamps = reports.stamps_df(
        [
            st(1, "c1", datetime(2026, 12, 12, 2, 0, tzinfo=UTC)),
            st(2, "c2", datetime(2026, 12, 11, 15, 0, tzinfo=UTC)),
            st(3, "c1", datetime(2026, 12, 13, 15, 0, tzinfo=UTC)),
        ]
    )
    out = reports.stamps_per_period(stamps, "D")
    assert out["period"].dt.strftime("%Y-%m-%d").tolist() == [
        "2026-12-11",
        "2026-12-12",
        "2026-12-13",
    ]
    assert out["stamps"].tolist() == [2, 0, 1]


def test_stamps_per_week_starts_monday() -> None:
    stamps = reports.stamps_df(
        [
            st(1, "c1", datetime(2026, 12, 14, 15, 0, tzinfo=UTC)),  # Monday
            st(2, "c1", datetime(2026, 12, 20, 15, 0, tzinfo=UTC)),  # Sunday, same week
            st(3, "c1", datetime(2026, 12, 28, 15, 0, tzinfo=UTC)),  # two weeks later
        ]
    )
    out = reports.stamps_per_period(stamps, "W")
    assert out["period"].dt.strftime("%Y-%m-%d").tolist() == [
        "2026-12-14",
        "2026-12-21",
        "2026-12-28",
    ]
    assert out["stamps"].tolist() == [2, 0, 1]


def test_empty_inputs() -> None:
    empty = reports.stamps_df([])
    assert reports.stamps_per_period(empty).empty
    assert reports.active_customers(empty, NOW) == 0
    assert reports.repeat_visit_rate(empty) == 0.0
    assert reports.top_customers(empty, customers()).empty
    assert reports.redemptions_count(reports.redemptions_df([])) == 0


def test_invalid_freq() -> None:
    import pytest

    with pytest.raises(ValueError):
        reports.stamps_per_period(reports.stamps_df([]), "M")


def test_active_customers_window() -> None:
    stamps = reports.stamps_df(
        [
            st(1, "c1", NOW - timedelta(days=29)),
            st(2, "c2", NOW - timedelta(days=30)),  # boundary: not counted
            st(3, "c3", NOW - timedelta(days=5)),
            st(4, "c3", NOW - timedelta(days=2)),
        ]
    )
    assert reports.active_customers(stamps, NOW) == 2


def test_repeat_rate_top_customers_and_redemptions() -> None:
    stamps = reports.stamps_df(
        [st(1, "c1", NOW), st(2, "c1", NOW), st(3, "c1", NOW), st(4, "c2", NOW), st(5, "c3", NOW)]
    )
    assert reports.repeat_visit_rate(stamps) == 1 / 3
    top = reports.top_customers(stamps, customers(), n=2)
    assert top.to_dict("records") == [
        {"name": "Ana", "stamps": 3},
        {"name": "Beto", "stamps": 1},
    ]
    reds = reports.redemptions_df(
        [
            Redemption(
                id="r",
                customer_id="c1",
                rule_id="r",
                created_at=NOW,
                stamps_consumed=5,
                stamp_ids="",
            )
        ]
    )
    assert reports.redemptions_count(reds) == 1


def test_top_customers_unknown_customer_label() -> None:
    stamps = reports.stamps_df([st(1, "ghost", NOW)])
    assert reports.top_customers(stamps, customers())["name"].tolist() == ["(desconocido)"]
