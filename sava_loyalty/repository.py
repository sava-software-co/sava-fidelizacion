"""Storage layer: a ``Repository`` protocol and three implementations.

* ``InMemoryRepository`` - tests.
* ``ExcelRepository``    - local/demo use (default). One sheet per entity, atomic file replace.
* ``GoogleSheetsRepository`` - low-traffic production. No transactions, API write limits.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .models import AuthCode, Business, Customer, LoyaltyRule, Redemption, RowMixin, Stamp

TABLES: dict[str, list[str]] = {
    "businesses": [
        "id",
        "name",
        "logo_path",
        "primary_color",
        "whatsapp",
        "payment_url",
        "active_rule_id",
        "data_policy_url",
        "code_ttl_minutes",
        "style",
    ],
    "rules": [
        "id",
        "business_id",
        "version",
        "created_at",
        "rule_type",
        "stamps_required",
        "reward_description",
        "min_purchase_cop",
        "min_hours_between_stamps",
        "stamp_expiry_days",
        "carry_over",
        "cop_per_point",
        "tiers",
        "stamp_value_cop",
        "max_stamps_per_purchase",
    ],
    "customers": ["id", "name", "phone_e164", "created_at", "data_consent", "consent_at"],
    "stamps": [
        "id",
        "customer_id",
        "rule_id",
        "created_at",
        "auth_code_id",
        "amount_cop",
        "staff_label",
        "points",
    ],
    "auth_codes": [
        "id",
        "code_hash",
        "created_at",
        "expires_at",
        "staff_label",
        "used_at",
        "used_by_customer_id",
        "amount_cop",
    ],
    "redemptions": [
        "id",
        "customer_id",
        "rule_id",
        "created_at",
        "stamps_consumed",
        "stamp_ids",
        "staff_label",
        "points_consumed",
        "reward_label",
    ],
}

Row = dict[str, Any]
Data = dict[str, list[Row]]


class CodeAlreadyUsedError(RuntimeError):
    """Another device used the same code between our read and our write."""


class CustomerExistsError(RuntimeError):
    """The phone was registered by someone else between our read and our write."""


class RewardAlreadyDeliveredError(RuntimeError):
    """A stamp of this redemption was already spent by another one."""


def replace_row(data: Data, table: str, key: str, row: Row) -> None:
    """Replace the row whose ``id`` equals ``key`` inside ``data``; append it if absent."""
    for i, existing in enumerate(data[table]):
        if existing.get("id") == key:
            data[table][i] = dict(row)
            return
    data[table].append(dict(row))


def delete_rows(data: Data, table: str, keys: set[str]) -> None:
    data[table] = [r for r in data[table] if r.get("id") not in keys]


def record_stamp_in(data: Data, used_code: AuthCode, stamp: Stamp) -> None:
    """Mark the code used and add the stamp, refusing a code that is already used."""
    current = next((r for r in data["auth_codes"] if r.get("id") == used_code.id), None)
    if current is not None and current.get("used_at") not in (None, ""):
        raise CodeAlreadyUsedError(used_code.id)
    replace_row(data, "auth_codes", used_code.id, used_code.to_row())
    data["stamps"].append(stamp.to_row())


def activate_rule_in(data: Data, rule: LoyaltyRule, business: Business) -> None:
    """Add the rule and point the business to it: both or none."""
    data["rules"].append(rule.to_row())
    replace_row(data, "businesses", business.id, business.to_row())


def add_customer_in(data: Data, customer: Customer) -> None:
    if any(str(r.get("phone_e164")) == customer.phone_e164 for r in data["customers"]):
        raise CustomerExistsError(customer.phone_e164)
    data["customers"].append(customer.to_row())


def add_redemption_in(data: Data, redemption: Redemption) -> None:
    """Add a redemption, refusing stamps that another redemption already spent."""
    wanted = set(redemption.stamp_id_list)
    if wanted:
        for row in data["redemptions"]:
            if wanted & set(str(row.get("stamp_ids") or "").split(";")):
                raise RewardAlreadyDeliveredError(redemption.customer_id)
    data["redemptions"].append(redemption.to_row())


@dataclass(frozen=True)
class DeletionCounts:
    customers: int = 0
    stamps: int = 0
    redemptions: int = 0
    auth_codes_unlinked: int = 0


def purge_customer(data: Data, customer_id: str) -> DeletionCounts:
    """Remove a customer and everything that names them, in place, across all tables.

    Stamps and redemptions are deleted; used one-time codes keep their row (they hold no personal
    data) but lose the link to the customer.
    """
    counts: dict[str, int] = {}
    for table in ("customers", "stamps", "redemptions"):
        key = "id" if table == "customers" else "customer_id"
        before = len(data.get(table, []))
        data[table] = [r for r in data.get(table, []) if r.get(key) != customer_id]
        counts[table] = before - len(data[table])
    unlinked = 0
    for row in data.get("auth_codes", []):
        if row.get("used_by_customer_id") == customer_id:
            row["used_by_customer_id"] = ""
            unlinked += 1
    return DeletionCounts(
        customers=counts["customers"],
        stamps=counts["stamps"],
        redemptions=counts["redemptions"],
        auth_codes_unlinked=unlinked,
    )


def add_code_in(data: Data, code: AuthCode, prune_ids: set[str]) -> None:
    if prune_ids:
        delete_rows(data, "auth_codes", prune_ids)
    data["auth_codes"].append(code.to_row())


@runtime_checkable
class Repository(Protocol):
    def get_business(self) -> Business | None: ...
    def save_business(self, business: Business) -> None: ...
    def add_rule(self, rule: LoyaltyRule) -> None: ...
    def activate_rule(self, rule: LoyaltyRule, business: Business) -> None: ...
    def list_rules(self) -> list[LoyaltyRule]: ...
    def get_rule(self, rule_id: str) -> LoyaltyRule | None: ...
    def add_customer(self, customer: Customer) -> None: ...
    def get_customer_by_phone(self, phone_e164: str) -> Customer | None: ...
    def list_customers(self) -> list[Customer]: ...
    def add_stamp(self, stamp: Stamp) -> None: ...
    def list_stamps(self, customer_id: str | None = None) -> list[Stamp]: ...
    def add_auth_code(self, code: AuthCode, prune_ids: Iterable[str] = ()) -> None: ...
    def list_auth_codes(self) -> list[AuthCode]: ...
    def get_auth_code_by_hash(self, code_hash: str) -> AuthCode | None: ...
    def update_auth_code(self, code: AuthCode) -> None: ...
    def record_stamp(self, used_code: AuthCode, stamp: Stamp) -> None: ...
    def add_redemption(self, redemption: Redemption) -> None: ...
    def list_redemptions(self, customer_id: str | None = None) -> list[Redemption]: ...
    def delete_customer(self, customer_id: str) -> DeletionCounts: ...


class _TableRepository:
    """Implements the protocol on top of three row primitives supplied by subclasses."""

    # -- primitives -------------------------------------------------------------------
    def _read(self, table: str) -> list[Row]:
        raise NotImplementedError

    def _append(self, table: str, row: Row) -> None:
        raise NotImplementedError

    def _replace(self, table: str, key: str, row: Row) -> None:
        """Replace the row whose ``id`` equals ``key``; append it if absent."""
        raise NotImplementedError

    def _delete(self, table: str, keys: set[str]) -> None:
        raise NotImplementedError

    # -- helpers ----------------------------------------------------------------------
    def _all(self, table: str, cls: type[RowMixin]) -> list[Any]:
        return [cls.from_row(r) for r in self._read(table) if r.get("id") not in (None, "")]

    # -- business / rules -------------------------------------------------------------
    def get_business(self) -> Business | None:
        rows = self._all("businesses", Business)
        return rows[0] if rows else None

    def save_business(self, business: Business) -> None:
        existing = self.get_business()
        key = existing.id if existing else business.id
        self._replace("businesses", key, business.to_row())

    def add_rule(self, rule: LoyaltyRule) -> None:
        self._append("rules", rule.to_row())

    def activate_rule(self, rule: LoyaltyRule, business: Business) -> None:
        """Save a new rule and make it the active one. Whole-file backends do it in one write."""
        self.add_rule(rule)
        self.save_business(business)

    def list_rules(self) -> list[LoyaltyRule]:
        return sorted(self._all("rules", LoyaltyRule), key=lambda r: r.version)

    def get_rule(self, rule_id: str) -> LoyaltyRule | None:
        return next((r for r in self.list_rules() if r.id == rule_id), None)

    # -- customers --------------------------------------------------------------------
    def add_customer(self, customer: Customer) -> None:
        self._append("customers", customer.to_row())

    def get_customer_by_phone(self, phone_e164: str) -> Customer | None:
        return next((c for c in self.list_customers() if c.phone_e164 == phone_e164), None)

    def list_customers(self) -> list[Customer]:
        return self._all("customers", Customer)

    # -- stamps -----------------------------------------------------------------------
    def add_stamp(self, stamp: Stamp) -> None:
        self._append("stamps", stamp.to_row())

    def list_stamps(self, customer_id: str | None = None) -> list[Stamp]:
        stamps = self._all("stamps", Stamp)
        return [s for s in stamps if customer_id is None or s.customer_id == customer_id]

    # -- auth codes -------------------------------------------------------------------
    def add_auth_code(self, code: AuthCode, prune_ids: Iterable[str] = ()) -> None:
        """Add a code and drop ``prune_ids`` (stale codes). Whole-file backends do it in one
        write; this fallback (Google Sheets) does it in two."""
        prune = set(prune_ids)
        if prune:
            self._delete("auth_codes", prune)
        self._append("auth_codes", code.to_row())

    def list_auth_codes(self) -> list[AuthCode]:
        return self._all("auth_codes", AuthCode)

    def get_auth_code_by_hash(self, code_hash: str) -> AuthCode | None:
        return next((c for c in self.list_auth_codes() if c.code_hash == code_hash), None)

    def update_auth_code(self, code: AuthCode) -> None:
        self._replace("auth_codes", code.id, code.to_row())

    def record_stamp(self, used_code: AuthCode, stamp: Stamp) -> None:
        """Mark the code used and add the stamp. Whole-file backends do it in one atomic
        write (and refuse a code another device used meanwhile); this fallback does two."""
        self.update_auth_code(used_code)
        self.add_stamp(stamp)

    # -- redemptions ------------------------------------------------------------------
    def add_redemption(self, redemption: Redemption) -> None:
        self._append("redemptions", redemption.to_row())

    def list_redemptions(self, customer_id: str | None = None) -> list[Redemption]:
        rows = self._all("redemptions", Redemption)
        return [r for r in rows if customer_id is None or r.customer_id == customer_id]

    # -- deletion (Ley 1581) ----------------------------------------------------------
    def delete_customer(self, customer_id: str) -> DeletionCounts:
        """Remove the customer, their stamps and redemptions. Whole-file backends do it in one
        write; this fallback (Google Sheets) does one write per table."""
        data = {t: self._read(t) for t in ("customers", "stamps", "redemptions", "auth_codes")}
        before = {t: [dict(r) for r in rows] for t, rows in data.items()}
        counts = purge_customer(data, customer_id)
        for table in ("customers", "stamps", "redemptions"):
            gone = {r["id"] for r in before[table]} - {r["id"] for r in data[table]}
            if gone:
                self._delete(table, gone)
        for old, new in zip(before["auth_codes"], data["auth_codes"], strict=True):
            if old != new:
                self._replace("auth_codes", new["id"], new)
        return counts


class _WholeFileRepository(_TableRepository):
    """Backends that read and write every table at once: each change is one write."""

    def _modify(self, change: Callable[[Data], None]) -> None:
        raise NotImplementedError

    def _append(self, table: str, row: Row) -> None:
        self._modify(lambda data: data[table].append(dict(row)))

    def _replace(self, table: str, key: str, row: Row) -> None:
        self._modify(lambda data: replace_row(data, table, key, row))

    def _delete(self, table: str, keys: set[str]) -> None:
        self._modify(lambda data: delete_rows(data, table, keys))

    def add_auth_code(self, code: AuthCode, prune_ids: Iterable[str] = ()) -> None:
        prune = set(prune_ids)
        self._modify(lambda data: add_code_in(data, code, prune))

    def activate_rule(self, rule: LoyaltyRule, business: Business) -> None:
        self._modify(lambda data: activate_rule_in(data, rule, business))

    def add_customer(self, customer: Customer) -> None:
        self._modify(lambda data: add_customer_in(data, customer))

    def add_redemption(self, redemption: Redemption) -> None:
        self._modify(lambda data: add_redemption_in(data, redemption))

    def record_stamp(self, used_code: AuthCode, stamp: Stamp) -> None:
        self._modify(lambda data: record_stamp_in(data, used_code, stamp))

    def delete_customer(self, customer_id: str) -> DeletionCounts:
        """One write (one commit on GitHub) removes the customer and their history."""
        result: list[DeletionCounts] = []

        def change(data: Data) -> None:
            result[:] = [purge_customer(data, customer_id)]

        self._modify(change)
        return result[0]


class InMemoryRepository(_WholeFileRepository):
    def __init__(self) -> None:
        self._data: dict[str, list[Row]] = {t: [] for t in TABLES}

    def _read(self, table: str) -> list[Row]:
        return [dict(r) for r in self._data[table]]

    def _modify(self, change: Callable[[Data], None]) -> None:
        data = {t: [dict(r) for r in rows] for t, rows in self._data.items()}
        change(data)  # on error nothing is kept, like the file backends
        self._data = data


def workbook_to_data(source: Any) -> dict[str, list[Row]]:
    """Read every entity sheet from an .xlsx path or file-like object."""
    import openpyxl

    wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
    try:
        data: dict[str, list[Row]] = {}
        for table in TABLES:
            rows: list[Row] = []
            if table in wb.sheetnames:
                it = wb[table].iter_rows(values_only=True)
                header = next(it, None)
                if header:
                    names = [str(h) for h in header if h is not None]
                    for values in it:
                        if all(v is None for v in values):
                            continue
                        rows.append(dict(zip(names, values, strict=False)))
            data[table] = rows
        return data
    finally:
        wb.close()


def data_to_workbook_bytes(data: dict[str, list[Row]]) -> bytes:
    """Serialize all tables to .xlsx bytes (text is forced to string cells: no formulas)."""
    import io

    import openpyxl

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for table, cols in TABLES.items():
        ws = wb.create_sheet(table)
        ws.append(cols)
        for row in data.get(table, []):
            ws.append([row.get(c) for c in cols])
        for r in ws.iter_rows(min_row=2):
            for cell in r:
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # never let text starting with "=" become a formula
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class ExcelRepository(_WholeFileRepository):
    """One ``.xlsx`` file, one sheet per entity. Every write is a locked, atomic file replace."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = Path(path)
        self._lock = threading.RLock()
        with self._lock:
            if not self._path.exists():
                self._write_all({t: [] for t in TABLES})

    def _read_all(self) -> dict[str, list[Row]]:
        return workbook_to_data(self._path)

    def _write_all(self, data: dict[str, list[Row]]) -> None:
        payload = data_to_workbook_bytes(data)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=self._path.parent)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
            os.replace(tmp, self._path)
        finally:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(tmp)

    def _read(self, table: str) -> list[Row]:
        with self._lock:
            return self._read_all()[table]

    def _modify(self, change: Callable[[Data], None]) -> None:
        with self._lock:
            data = self._read_all()
            change(data)
            self._write_all(data)


class GoogleSheetsRepository(_TableRepository):
    """Google Sheets backend. Fits ONE business with low traffic: the API has write-rate limits
    and there are no transactions. Move to Supabase/Postgres when a client outgrows it."""

    def __init__(self, spreadsheet: Any) -> None:
        self._sh = spreadsheet
        self._lock = threading.RLock()
        self._ws: dict[str, Any] = {}
        existing = {ws.title: ws for ws in self._sh.worksheets()}
        for table, cols in TABLES.items():
            ws = existing.get(table) or self._sh.add_worksheet(
                title=table, rows=1000, cols=len(cols)
            )
            if not ws.get_all_values():
                ws.append_row(cols, value_input_option="RAW")
            self._ws[table] = ws

    @classmethod
    def from_service_account(cls, info: dict[str, Any], sheet_id: str) -> GoogleSheetsRepository:
        import gspread

        client = gspread.service_account_from_dict(dict(info))
        return cls(client.open_by_key(sheet_id))

    def _values(self, table: str) -> list[list[Any]]:
        return self._ws[table].get_all_values(value_render_option="UNFORMATTED_VALUE")

    def _read(self, table: str) -> list[Row]:
        with self._lock:
            values = self._values(table)
        if not values:
            return []
        header = [str(h) for h in values[0]]
        return [dict(zip(header, r, strict=False)) for r in values[1:] if any(c != "" for c in r)]

    @staticmethod
    def _cells(table: str, row: Row) -> list[Any]:
        return ["" if row.get(c) is None else row.get(c) for c in TABLES[table]]

    def _append(self, table: str, row: Row) -> None:
        with self._lock:
            self._ws[table].append_row(self._cells(table, row), value_input_option="RAW")

    def _replace(self, table: str, key: str, row: Row) -> None:
        with self._lock:
            values = self._values(table)
            for idx, existing in enumerate(values[1:], start=2):
                if existing and existing[0] == key:
                    last_col = chr(ord("A") + len(TABLES[table]) - 1)
                    self._ws[table].update(
                        values=[self._cells(table, row)],
                        range_name=f"A{idx}:{last_col}{idx}",
                        value_input_option="RAW",
                    )
                    return
            self._ws[table].append_row(self._cells(table, row), value_input_option="RAW")

    def _delete(self, table: str, keys: set[str]) -> None:
        with self._lock:
            values = self._values(table)
            doomed = [i for i, r in enumerate(values[1:], start=2) if r and r[0] in keys]
            for idx in reversed(doomed):  # bottom-up so earlier row numbers stay valid
                self._ws[table].delete_rows(idx)
