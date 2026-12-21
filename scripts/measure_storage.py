"""Measure how much one business writes to the data repository: one workbook vs monthly files.

Simulates a business with the real code (no network): every day gets ``--stamps-per-day`` stamps and one new
customer per 5 stamps. One save per day is simulated and multiplied by the real saves of the day (one commit per
stamp), because the weight of a save depends on what is accumulated, not on how many saves happened that day.

    python scripts/measure_storage.py --months 6 --stamps-per-day 40
"""

from __future__ import annotations

import argparse
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sava_loyalty.partitioned_store import PartitionedClient  # noqa: E402
from sava_loyalty.repository import TABLES, Data, data_to_workbook_bytes  # noqa: E402


class CountingFiles:
    """In-memory FileStore that adds up the bytes written."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}
        self.written = 0
        self._n = 0

    def list_files(self, folder: str) -> dict[str, str]:
        prefix = folder.rstrip("/") + "/"
        return {
            p: s
            for p, (_, s) in self.files.items()
            if p.startswith(prefix) and "/" not in p[len(prefix) :]
        }

    def read_file(self, path: str) -> tuple[bytes, str] | None:
        return self.files.get(path)

    def write_file(self, path: str, content: bytes, sha: str | None, message: str) -> str:
        self._n += 1
        self.written += len(content)
        self.files[path] = (content, f"s{self._n}")
        return f"s{self._n}"

    def delete_file(self, path: str, sha: str, message: str) -> None:
        self.files.pop(path, None)

    def is_private(self) -> bool:
        return True


def _day_rows(day: date, stamps: int, first: int) -> Data:
    when = datetime(day.year, day.month, day.day, 17, 0, tzinfo=UTC).isoformat()
    rows: Data = {t: [] for t in TABLES}
    for i in range(stamps):
        n = first + i
        if n % 5 == 0:
            rows["customers"].append(
                {
                    "id": uuid.uuid4().hex,
                    "name": f"Cliente {n}",
                    "phone_e164": f"+5730{n:08d}",
                    "created_at": when,
                    "data_consent": 1,
                    "consent_at": when,
                }
            )
        rows["stamps"].append(
            {
                "id": uuid.uuid4().hex,
                "customer_id": uuid.uuid4().hex,
                "rule_id": "r1",
                "created_at": when,
                "auth_code_id": "",
                "amount_cop": 50000,
                "staff_label": "mostrador",
            }
        )
    return rows


def simulate(months: int, stamps_per_day: int) -> dict[str, float]:
    files = CountingFiles()
    client = PartitionedClient(files, "negocios/x")
    data: Data = {t: [] for t in TABLES}
    first = 0
    single_total = split_total = 0
    single_last = split_last = 0
    day = date(2026, 1, 1)
    end = date(2026 + months // 12, months % 12 + 1, 1)
    days = 0
    while day < end:
        for table, rows in _day_rows(day, stamps_per_day, first).items():
            data[table].extend(rows)
        first += stamps_per_day
        before = files.written
        client.put_file(data_to_workbook_bytes(data), None, "dia")
        single_last = len(data_to_workbook_bytes(data))
        split_last = files.written - before
        single_total += single_last * stamps_per_day
        split_total += split_last * stamps_per_day
        day += timedelta(days=1)
        days += 1
    return {
        "saves": stamps_per_day * days,
        "single_mb": single_total / 1e6,
        "split_mb": split_total / 1e6,
        "single_kb_last": single_last / 1e3,
        "split_kb_last": split_last / 1e3,
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--months", type=int, default=6)
    ap.add_argument("--stamps-per-day", type=int, default=20)
    a = ap.parse_args()
    r = simulate(a.months, a.stamps_per_day)
    print(f"{a.months} meses, {a.stamps_per_day} sellos/día ({r['saves']:.0f} guardados en total)")
    print(
        f"  Un libro:          {r['single_mb']:9.1f} MB escritos (al final cada guardado pesa {r['single_kb_last']:.0f} KB)"
    )
    print(
        f"  Partido por mes:   {r['split_mb']:9.1f} MB escritos (al final cada guardado pesa {r['split_kb_last']:.0f} KB)"
    )
    if r["split_mb"]:
        print(f"  Ahorro: {r['single_mb'] / r['split_mb']:.1f} veces menos")


if __name__ == "__main__":
    main()
