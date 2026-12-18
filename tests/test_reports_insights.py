"""Program-health reports: return frequency, at-risk customers, redemption rate, new customers."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from sava_loyalty import exports, reports
from sava_loyalty.models import Customer, Redemption, Stamp

NOW = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)  # 13:00 on Dec 18 in Bogota


def stamp(i: int, cust: str, when: datetime) -> Stamp:
    return Stamp(id=f"s{i}", customer_id=cust, rule_id="r", created_at=when, auth_code_id="a")


def ago(days: float) -> datetime:
    return NOW - timedelta(days=days)


def stamps_df(spec: dict[str, list[float]]) -> pd.DataFrame:
    rows, i = [], 0
    for cust, ages in spec.items():
        for age in ages:
            rows.append(stamp(i, cust, ago(age)))
            i += 1
    return reports.stamps_df(rows)


def customer(cid: str, name: str, n: int, *, created: datetime = NOW, consent: bool = True):
    return Customer(
        id=cid,
        name=name,
        phone_e164=f"+57300000000{n}",
        created_at=created,
        data_consent=consent,
        consent_at=created if consent else None,
    )


def customers_df(*items: Customer) -> pd.DataFrame:
    return reports.customers_df(items)


def red(i: int, cust: str, when: datetime) -> Redemption:
    return Redemption(
        id=f"r{i}", customer_id=cust, rule_id="r", created_at=when, stamps_consumed=5, stamp_ids=""
    )


# --------------------------------------------------------------------------- return frequency
def test_return_intervals_empty_and_single_stamp() -> None:
    assert reports.return_intervals(reports.stamps_df([])).empty
    assert reports.return_intervals(stamps_df({"c1": [5]})).empty
    assert reports.median_return_days(reports.stamps_df([])) is None
    assert reports.median_return_days(stamps_df({"c1": [5]})) is None


def test_return_intervals_median_per_customer_is_order_independent() -> None:
    out = reports.return_intervals(stamps_df({"c1": [0, 40, 10, 30], "c2": [3, 1], "c3": [7]}))
    assert out.to_dict() == {"c1": pytest.approx(10.0), "c2": pytest.approx(2.0)}
    # Overall: median of each customer's own median (10 and 2) -> 6.
    spec = {"c1": [0, 40, 10, 30], "c2": [3, 1], "c3": [7]}
    assert reports.median_return_days(stamps_df(spec)) == pytest.approx(6.0)


def test_return_intervals_are_fractional_days() -> None:
    out = reports.return_intervals(stamps_df({"c1": [2, 1.5]}))
    assert out["c1"] == pytest.approx(0.5)


# --------------------------------------------------------------------------- at risk
def test_at_risk_empty_inputs() -> None:
    empty = reports.at_risk_customers(reports.stamps_df([]), customers_df(), NOW)
    assert empty.empty and list(empty.columns) == reports.AT_RISK_COLS
    one = reports.at_risk_customers(
        stamps_df({"c1": [300]}), customers_df(customer("c1", "Ana", 1)), NOW
    )
    assert one.empty  # a single stamp is not a habit yet


def test_at_risk_uses_max_of_30_days_and_twice_the_usual_interval() -> None:
    spec = {
        "c1": [100, 90],  # usual 10 -> threshold 30; 90 days away -> at risk
        "c2": [40, 35],  # usual 5 -> threshold 30; 35 days away -> at risk
        "c3": [25, 20],  # 20 days away -> fine
        "c4": [70, 40],  # usual 30 -> threshold 60; 40 days away -> fine
        "c5": [200],  # single stamp -> ignored
    }
    cust = customers_df(
        customer("c1", "Ana López", 1),
        customer("c2", "Beto", 2, consent=False),
        customer("c3", "Caro", 3),
        customer("c4", "Dani", 4),
        customer("c5", "Eva", 5),
    )
    out = reports.at_risk_customers(stamps_df(spec), cust, NOW)
    assert out["customer_id"].tolist() == ["c1", "c2"]  # longest absence first
    first = out.iloc[0]
    assert first["first_name"] == "Ana"
    assert first["days_since"] == 90
    assert first["usual_days"] == pytest.approx(10.0)
    assert first["phone_e164"] == "+573000000001"
    assert bool(out.iloc[1]["data_consent"]) is False


def test_at_risk_threshold_is_strict_and_customisable() -> None:
    cust = customers_df(customer("c1", "Ana", 1))
    on_limit = stamps_df({"c1": [40, 30]})  # exactly 30 days: not yet at risk
    assert reports.at_risk_customers(on_limit, cust, NOW).empty
    assert len(reports.at_risk_customers(on_limit, cust, NOW, min_days=29)) == 1
    usual_20 = stamps_df({"c1": [75, 55, 35]})  # usual 20 -> threshold 40 with factor 2
    assert reports.at_risk_customers(usual_20, cust, NOW).empty
    assert len(reports.at_risk_customers(usual_20, cust, NOW, factor=1.5)) == 1


def test_at_risk_counts_bogota_calendar_days() -> None:
    cust = customers_df(customer("c1", "Ana", 1), customer("c2", "Beto", 2))
    rows = [
        stamp(1, "c1", datetime(2026, 11, 10, 15, 0, tzinfo=UTC)),
        # 04:30 UTC on Nov 18 is 23:30 on Nov 17 in Bogota -> 31 days before Dec 18.
        stamp(2, "c1", datetime(2026, 11, 18, 4, 30, tzinfo=UTC)),
        stamp(3, "c2", datetime(2026, 11, 10, 15, 0, tzinfo=UTC)),
        # 05:30 UTC on Nov 18 is 00:30 on Nov 18 in Bogota -> 30 days: not at risk.
        stamp(4, "c2", datetime(2026, 11, 18, 5, 30, tzinfo=UTC)),
    ]
    out = reports.at_risk_customers(reports.stamps_df(rows), cust, NOW)
    assert out["customer_id"].tolist() == ["c1"]
    assert out.iloc[0]["days_since"] == 31


def test_at_risk_skips_stamps_of_unknown_customers() -> None:
    out = reports.at_risk_customers(stamps_df({"ghost": [100, 90]}), customers_df(), NOW)
    assert out.empty


# --------------------------------------------------------------------------- 30-day counters
def test_new_customers_window() -> None:
    cust = customers_df(
        customer("c1", "Ana", 1, created=ago(29)),
        customer("c2", "Beto", 2, created=ago(30)),  # boundary: not new
        customer("c3", "Caro", 3, created=ago(1)),
    )
    assert reports.new_customers(cust, NOW) == 2
    assert reports.new_customers(customers_df(), NOW) == 0
    assert reports.new_customers(cust, NOW, days=60) == 3


def test_redemptions_since_window() -> None:
    reds = reports.redemptions_df([red(1, "c1", ago(10)), red(2, "c2", ago(30)), red(3, "c1", NOW)])
    assert reports.redemptions_since(reds, NOW) == 2
    assert reports.redemptions_since(reports.redemptions_df([]), NOW) == 0


def test_redemption_rate() -> None:
    empty = reports.redemptions_df([])
    assert reports.redemption_rate(empty, set()) is None
    assert reports.redemption_rate(empty, {"c1"}) == 0.0
    reds = reports.redemptions_df([red(1, "c1", ago(40)), red(2, "c1", ago(5))])
    assert reports.redemption_rate(reds, set()) == 1.0  # repeat redemptions count once
    assert reports.redemption_rate(reds, ["c2"]) == 0.5
    assert reports.redemption_rate(reds, {"c1", "c2", "c3"}) == pytest.approx(1 / 3)


# --------------------------------------------------------------------------- CSV export
def test_at_risk_csv_is_safe_and_formatted() -> None:
    cust = customers_df(customer("c1", "=HYPERLINK()", 1))
    at_risk = reports.at_risk_customers(stamps_df({"c1": [100, 90]}), cust, NOW)
    raw = exports.at_risk_csv(at_risk)
    assert raw.startswith(b"\xef\xbb\xbf")
    df = pd.read_csv(io.BytesIO(raw), dtype=str)
    assert list(df.columns) == [
        "nombre",
        "celular",
        "ultima_visita",
        "dias_sin_venir",
        "frecuencia_habitual_dias",
        "consentimiento",
    ]
    row = df.iloc[0]
    assert row["nombre"] == "'=HYPERLINK()"
    assert row["celular"] == "300 000 0001"
    assert row["ultima_visita"] == "2026-09-19 13:00"
    assert row["dias_sin_venir"] == "90"
    assert row["frecuencia_habitual_dias"] == "10.0"
    assert row["consentimiento"] == "sí"


def test_at_risk_csv_empty_has_headers() -> None:
    empty = reports.at_risk_customers(reports.stamps_df([]), customers_df(), NOW)
    df = pd.read_csv(io.BytesIO(exports.at_risk_csv(empty)))
    assert df.empty and "dias_sin_venir" in df.columns
