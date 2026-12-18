"""CSV exports for the admin (Excel-friendly, formula-injection safe, Bogota timestamps)."""

from __future__ import annotations

import io
import zipfile

import pandas as pd

from .clock import BOGOTA
from .phone import format_phone
from .sanitize import csv_safe


def _local(series: pd.Series) -> pd.Series:
    return series.dt.tz_convert(BOGOTA).dt.strftime("%Y-%m-%d %H:%M")


def _to_csv(df: pd.DataFrame) -> bytes:
    safe = df.map(csv_safe)
    return safe.to_csv(index=False).encode("utf-8-sig")  # BOM so Excel reads accents


def customers_csv(customers: pd.DataFrame) -> bytes:
    df = pd.DataFrame(
        {
            "nombre": customers["name"],
            "celular": customers["phone_e164"].map(format_phone),
            "registrado": _local(customers["created_at"]) if len(customers) else [],
            "consentimiento": customers["data_consent"].map({True: "sí", False: "no"}),
        }
    )
    return _to_csv(df)


def stamps_csv(stamps: pd.DataFrame, customers: pd.DataFrame) -> bytes:
    names = customers.set_index("id")["name"]
    phones = customers.set_index("id")["phone_e164"].map(format_phone)
    df = pd.DataFrame(
        {
            "fecha": _local(stamps["created_at"]) if len(stamps) else [],
            "cliente": stamps["customer_id"].map(names).fillna("(desconocido)"),
            "celular": stamps["customer_id"].map(phones).fillna(""),
            "monto_cop": stamps["amount_cop"],
            "personal": stamps["staff_label"],
        }
    )
    return _to_csv(df)


def lapsed_csv(lapsed: pd.DataFrame, consent: dict[str, bool]) -> bytes:
    """Lapsed customers (output of ``retention.lapsed_customers``) as a call/WhatsApp list."""
    df = pd.DataFrame(
        {
            "nombre": lapsed["name"],
            "celular": lapsed["phone_e164"].map(format_phone),
            "ultima_visita": _local(lapsed["last_visit"]) if len(lapsed) else [],
            "dias_sin_venir": lapsed["days_since"],
            "sellos": lapsed["stamps"],
            "consentimiento": lapsed["customer_id"].map(
                lambda cid: "sí" if consent.get(cid) else "no"
            ),
        }
    )
    return _to_csv(df)


def all_data_zip(customers: pd.DataFrame, stamps: pd.DataFrame) -> bytes:
    """One download with every CSV the admin may need (clientes.csv and sellos.csv)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("clientes.csv", customers_csv(customers))
        archive.writestr("sellos.csv", stamps_csv(stamps, customers))
    return buffer.getvalue()
