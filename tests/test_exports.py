from __future__ import annotations

import io
from datetime import UTC, datetime

import pandas as pd

from sava_loyalty import exports, reports
from sava_loyalty.models import Customer, Stamp

NOW = datetime(2026, 12, 18, 2, 30, tzinfo=UTC)  # 21:30 on the 17th in Bogota


def test_customers_csv_is_safe_and_formatted() -> None:
    cust = Customer(
        id="c1",
        name="=cmd()",
        phone_e164="+573001234567",
        created_at=NOW,
        data_consent=True,
        consent_at=NOW,
    )
    raw = exports.customers_csv(reports.customers_df([cust]))
    assert raw.startswith(b"\xef\xbb\xbf")
    df = pd.read_csv(io.BytesIO(raw), dtype=str)
    assert df.loc[0, "nombre"] == "'=cmd()"
    assert df.loc[0, "celular"] == "300 123 4567"
    assert df.loc[0, "registrado"] == "2026-12-17 21:30"
    assert df.loc[0, "consentimiento"] == "sí"


def test_stamps_csv_joins_customer_and_handles_empty() -> None:
    cust = Customer(
        id="c1",
        name="Ana",
        phone_e164="+573001234567",
        created_at=NOW,
        data_consent=True,
        consent_at=NOW,
    )
    stamp = Stamp(
        id="s",
        customer_id="c1",
        rule_id="r",
        created_at=NOW,
        auth_code_id="a",
        amount_cop=50_000,
        staff_label="Carlos",
    )
    df = pd.read_csv(
        io.BytesIO(exports.stamps_csv(reports.stamps_df([stamp]), reports.customers_df([cust]))),
        dtype=str,
    )
    assert df.loc[0, "cliente"] == "Ana" and df.loc[0, "monto_cop"] == "50000"
    empty = exports.stamps_csv(reports.stamps_df([]), reports.customers_df([]))
    assert empty.decode("utf-8-sig").startswith("fecha,cliente")
    assert exports.customers_csv(reports.customers_df([])).decode("utf-8-sig").startswith("nombre")


def test_lapsed_csv_lists_lapsed_customers_with_consent() -> None:
    from datetime import timedelta

    from sava_loyalty import retention

    customers = [
        Customer(
            id=cid,
            name=name,
            phone_e164=phone,
            created_at=NOW - timedelta(days=90),
            data_consent=cid == "c1",
            consent_at=NOW if cid == "c1" else None,
        )
        for cid, name, phone in [("c1", "@Ana", "+573001234567"), ("c2", "Luis", "+573007654321")]
    ]
    stamps = [
        Stamp(
            id=f"s{i}",
            customer_id=cid,
            rule_id="r",
            created_at=NOW - timedelta(days=days),
            auth_code_id="pin",
            amount_cop=None,
            staff_label="",
        )
        for i, (cid, days) in enumerate([("c1", 40), ("c1", 45), ("c2", 35)])
    ]
    lapsed = retention.lapsed_customers(
        reports.stamps_df(stamps), reports.customers_df(customers), NOW, 30
    )
    consent = {c.id: c.data_consent for c in customers}
    df = pd.read_csv(io.BytesIO(exports.lapsed_csv(lapsed, consent)), dtype=str)
    assert list(df["nombre"]) == ["'@Ana", "Luis"]
    assert list(df["consentimiento"]) == ["sí", "no"]
    assert list(df["sellos"]) == ["2", "1"]
    assert list(df["dias_sin_venir"]) == ["40", "35"]
    assert df.loc[0, "celular"] == "300 123 4567"
    empty = exports.lapsed_csv(
        retention.lapsed_customers(reports.stamps_df([]), reports.customers_df([]), NOW, 30), {}
    )
    assert empty.decode("utf-8-sig").startswith("nombre,celular,ultima_visita")


def test_all_data_zip_holds_both_csvs() -> None:
    import zipfile

    empty = exports.all_data_zip(reports.customers_df([]), reports.stamps_df([]))
    with zipfile.ZipFile(io.BytesIO(empty)) as archive:
        assert sorted(archive.namelist()) == ["clientes.csv", "sellos.csv"]
        assert archive.read("clientes.csv").startswith(b"\xef\xbb\xbf")
