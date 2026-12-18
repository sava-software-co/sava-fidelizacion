"""CSV exports for the admin (Excel-friendly, formula-injection safe, Bogota timestamps)."""

from __future__ import annotations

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


def at_risk_csv(at_risk: pd.DataFrame) -> bytes:
    """At-risk customers (output of ``reports.at_risk_customers``) for a call/WhatsApp list."""
    df = pd.DataFrame(
        {
            "nombre": at_risk["name"],
            "celular": at_risk["phone_e164"].map(format_phone),
            "ultima_visita": _local(at_risk["last_visit"]) if len(at_risk) else [],
            "dias_sin_venir": at_risk["days_since"],
            "frecuencia_habitual_dias": at_risk["usual_days"].round(1) if len(at_risk) else [],
            "consentimiento": at_risk["data_consent"].map({True: "sí", False: "no"}),
        }
    )
    return _to_csv(df)
