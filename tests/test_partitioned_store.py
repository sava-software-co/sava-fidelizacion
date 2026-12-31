"""Monthly partition of one business (opt-in): same data, but a save only rewrites what changed."""

from __future__ import annotations

import io
from datetime import UTC, datetime

import pytest

from sava_loyalty.github_store import ConflictError, GitHubError, GitHubRepository
from sava_loyalty.models import Customer, Redemption, Stamp
from sava_loyalty.partitioned_store import (
    CATALOG,
    NO_DATE,
    PartitionedClient,
    fingerprint,
    month_of,
    split,
)
from sava_loyalty.repository import data_to_workbook_bytes

NOV = datetime(2026, 11, 20, 15, 0, tzinfo=UTC)
DEC = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)
FOLDER = "negocios/ana"


class MemoryFiles:
    """In-memory FileStore with sha-based locking that counts reads and writes."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}
        self.version = 0
        self.writes: list[str] = []
        self.deletes: list[str] = []
        self.reads = 0
        self.inject_conflicts = 0

    def list_files(self, folder: str) -> dict[str, str]:
        prefix = folder.rstrip("/") + "/"
        return {
            p: sha
            for p, (_, sha) in self.files.items()
            if p.startswith(prefix) and "/" not in p[len(prefix) :]
        }

    def read_file(self, path: str):
        self.reads += 1
        return self.files.get(path)

    def write_file(self, path: str, content: bytes, sha: str | None, message: str) -> str:
        if self.inject_conflicts:
            self.inject_conflicts -= 1
            raise ConflictError("stale")
        current = self.files[path][1] if path in self.files else None
        if sha != current:
            raise ConflictError("stale")
        self.version += 1
        self.files[path] = (content, f"sha{self.version}")
        self.writes.append(path)
        return self.files[path][1]

    def delete_file(self, path: str, sha: str, message: str) -> None:
        if path in self.files and self.files[path][1] != sha:
            raise ConflictError("stale")
        self.files.pop(path, None)
        self.deletes.append(path)

    def is_private(self) -> bool:
        return True


def person(i: int, when: datetime = DEC) -> Customer:
    return Customer(
        id=f"c{i}",
        name=f"Ana {i}",
        phone_e164=f"+573000000{i:03d}",
        created_at=when,
        data_consent=True,
        consent_at=when,
    )


def stamp(i: int, customer: str, when: datetime) -> Stamp:
    return Stamp(
        id=f"s{i}",
        customer_id=customer,
        rule_id="r1",
        created_at=when,
        auth_code_id="",
        amount_cop=1000,
    )


def repo_of(files: MemoryFiles) -> GitHubRepository:
    client = PartitionedClient(files, FOLDER, legacy_path=f"{FOLDER}.xlsx")
    return GitHubRepository(client, read_cache_seconds=0)


def test_month_is_cut_in_bogota_time() -> None:
    assert month_of("2026-12-01T03:00:00+00:00") == "2026-11"  # 22:00 of Nov 30 in Bogotá
    assert month_of("2026-12-01T05:00:00+00:00") == "2026-12"
    assert month_of("") == NO_DATE
    assert month_of(None) == NO_DATE
    assert month_of("basura") == NO_DATE


def test_split_puts_cold_tables_in_the_catalog_and_stamps_in_their_month() -> None:
    data = {
        "customers": [{"id": "c1"}],
        "stamps": [
            {"id": "a", "created_at": NOV.isoformat()},
            {"id": "b", "created_at": DEC.isoformat()},
            {"id": "c", "created_at": "roto"},
        ],
    }
    parts = split(data)
    assert set(parts) == {CATALOG, "2026-11", "2026-12", NO_DATE}
    assert parts[CATALOG]["customers"] == [{"id": "c1"}]
    assert [r["id"] for r in parts["2026-11"]["stamps"]] == ["a"]
    assert [r["id"] for r in parts[NO_DATE]["stamps"]] == ["c"]


def test_fingerprint_ignores_row_order_but_not_content() -> None:
    a = {"stamps": [{"id": "1"}, {"id": "2"}]}
    assert fingerprint(a) == fingerprint({"stamps": [{"id": "2"}, {"id": "1"}]})
    assert fingerprint(a) != fingerprint({"stamps": [{"id": "1"}, {"id": "3"}]})
    assert fingerprint({}) == fingerprint({"stamps": []})


def test_new_business_writes_only_its_catalog() -> None:
    files = MemoryFiles()
    repo_of(files)
    assert sorted(files.files) == [f"{FOLDER}/catalogo.xlsx"]


def test_round_trip_keeps_everything_and_one_file_per_month() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_stamp(stamp(1, "c1", NOV))
    repo.add_stamp(stamp(2, "c1", DEC))
    assert sorted(files.files) == [
        f"{FOLDER}/catalogo.xlsx",
        f"{FOLDER}/operacion/2026-11.xlsx",
        f"{FOLDER}/operacion/2026-12.xlsx",
    ]
    again = repo_of(files)  # another process, same files
    assert [c.id for c in again.list_customers()] == ["c1"]
    assert sorted(s.id for s in again.list_stamps()) == ["s1", "s2"]


def test_a_stamp_only_rewrites_the_current_month() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_stamp(stamp(1, "c1", NOV))
    repo.add_stamp(stamp(2, "c1", DEC))
    files.writes.clear()
    repo.add_stamp(stamp(3, "c1", DEC))
    assert files.writes == [
        f"{FOLDER}/operacion/2026-12.xlsx"
    ]  # November and the catalog stay untouched


def test_a_save_that_changes_nothing_writes_nothing() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    files.writes.clear()
    repo._modify(lambda data: None)  # noqa: SLF001 - the same data again
    assert files.writes == []


def test_the_size_of_a_save_does_not_grow_with_the_history() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo._modify(  # noqa: SLF001 - a long history in November, saved at once
        lambda data: data["stamps"].extend(stamp(i, "c1", NOV).to_row() for i in range(3000))
    )
    november = len(files.files[f"{FOLDER}/operacion/2026-11.xlsx"][0])
    files.writes.clear()
    repo.add_stamp(stamp(9999, "c1", DEC))
    assert files.writes == [f"{FOLDER}/operacion/2026-12.xlsx"]
    assert len(files.files[f"{FOLDER}/operacion/2026-12.xlsx"][0]) < november / 4


def test_reading_again_without_changes_reads_no_file() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_stamp(stamp(1, "c1", DEC))
    files.reads = 0
    for _ in range(3):
        repo.list_customers()
    assert files.reads == 0  # only the folder listing is checked


def test_a_change_made_elsewhere_is_picked_up() -> None:
    files = MemoryFiles()
    a, b = repo_of(files), repo_of(files)
    a.add_customer(person(1))
    b.add_customer(person(2))  # b reads a's catalog first, then adds
    assert {c.id for c in a.list_customers()} == {"c1", "c2"}


def test_conflicts_are_retried_on_fresh_data() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    files.inject_conflicts = 2
    repo.add_customer(person(1))
    assert len(repo.list_customers()) == 1


def test_a_partial_failure_does_not_repeat_what_was_already_written() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_stamp(stamp(1, "c1", NOV))
    files.writes.clear()
    original = files.write_file
    calls = {"n": 0}

    def flaky(path, content, sha, message):
        calls["n"] += 1
        if calls["n"] == 2:
            raise ConflictError("stale")
        return original(path, content, sha, message)

    files.write_file = flaky  # type: ignore[method-assign]

    def change(data) -> None:
        data["customers"].append(person(2).to_row())
        data["stamps"].append(stamp(2, "c1", NOV).to_row())

    repo._modify(change)  # noqa: SLF001 - catalog written, then the November file conflicts once
    assert files.writes.count(f"{FOLDER}/catalogo.xlsx") == 1  # not written twice
    assert {c.id for c in repo_of(files).list_customers()} == {"c1", "c2"}
    assert len(repo_of(files).list_stamps()) == 2


def test_a_month_left_without_rows_is_deleted() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_stamp(stamp(1, "c1", NOV))
    repo.delete_customer("c1")  # Ley 1581: the customer and everything of theirs goes
    assert f"{FOLDER}/operacion/2026-11.xlsx" in files.deletes
    assert sorted(files.files) == [f"{FOLDER}/catalogo.xlsx"]
    assert repo_of(files).list_stamps() == []


def test_a_business_stored_as_one_file_is_read_and_split_on_first_save() -> None:
    files = MemoryFiles()
    old = {
        "customers": [person(1).to_row()],
        "stamps": [stamp(1, "c1", NOV).to_row(), stamp(2, "c1", DEC).to_row()],
    }
    files.files[f"{FOLDER}.xlsx"] = (data_to_workbook_bytes(old), "legacy")
    repo = repo_of(files)
    assert sorted(s.id for s in repo.list_stamps()) == ["s1", "s2"]
    assert files.writes == []  # reading does not migrate
    repo.add_stamp(stamp(3, "c1", DEC))
    assert f"{FOLDER}/operacion/2026-11.xlsx" in files.writes
    assert f"{FOLDER}/operacion/2026-12.xlsx" in files.writes
    assert sorted(s.id for s in repo_of(files).list_stamps()) == ["s1", "s2", "s3"]


def test_without_legacy_path_a_missing_business_reads_as_empty() -> None:
    client = PartitionedClient(MemoryFiles(), FOLDER)
    assert client.get_file() is None


def test_redemptions_go_to_their_month_and_privacy_is_delegated() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_redemption(
        Redemption(
            id="r",
            customer_id="c1",
            rule_id="r1",
            created_at=DEC,
            stamps_consumed=5,
            stamp_ids="a;b",
        )
    )
    assert f"{FOLDER}/operacion/2026-12.xlsx" in files.files
    assert repo_of(files).list_redemptions()[0].id == "r"
    assert repo.is_private() is True


def test_http_file_store_uses_one_client_per_path(monkeypatch: pytest.MonkeyPatch) -> None:
    from sava_loyalty import partitioned_store
    from sava_loyalty.partitioned_store import HttpFileStore

    calls: list[tuple[str, str]] = []

    class FakeClient:
        def __init__(self, token, location, meter=None) -> None:
            self.path = location.path

        def list_folder(self):
            calls.append(("list", self.path))
            return {f"{self.path}/a.xlsx": "s"}

        def get_file(self):
            calls.append(("get", self.path))
            return (b"x", "s")

        def put_file(self, content, sha, message):
            calls.append(("put", self.path))
            return "s2"

        def delete_file(self, sha, message):
            calls.append(("delete", self.path))

        def is_private(self):
            return True

    monkeypatch.setattr(partitioned_store, "HttpGitHubClient", FakeClient)
    store = HttpFileStore("tok", "org/datos")
    assert store.list_files("negocios/ana") == {"negocios/ana/a.xlsx": "s"}
    assert store.read_file("negocios/ana/catalogo.xlsx") == (b"x", "s")
    assert store.write_file("negocios/ana/catalogo.xlsx", b"y", "s", "m") == "s2"
    store.delete_file("negocios/ana/operacion/2026-11.xlsx", "s", "m")
    assert store.is_private() is True
    assert store._client("negocios/ana") is store._client("negocios/ana")  # noqa: SLF001
    assert ("delete", "negocios/ana/operacion/2026-11.xlsx") in calls


def test_export_merges_the_months_into_one_workbook_and_reads_a_single_file_too() -> None:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from export_business import export

    from sava_loyalty.repository import workbook_to_data

    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    repo.add_stamp(stamp(1, "c1", NOV))
    repo.add_stamp(stamp(2, "c1", DEC))
    book = workbook_to_data(io.BytesIO(export(files, f"{FOLDER}.xlsx")))
    assert [c["id"] for c in book["customers"]] == ["c1"]
    assert sorted(s["id"] for s in book["stamps"]) == ["s1", "s2"]

    single = MemoryFiles()
    single.files["negocios/beto.xlsx"] = (
        data_to_workbook_bytes({"customers": [person(7).to_row()]}),
        "x",
    )
    assert [
        c["id"]
        for c in workbook_to_data(io.BytesIO(export(single, "negocios/beto.xlsx")))["customers"]
    ] == ["c7"]
    with pytest.raises(SystemExit, match="No hay datos"):
        export(MemoryFiles(), "negocios/nada.xlsx")


def test_a_listed_month_that_cannot_be_read_stops_instead_of_losing_it() -> None:
    files = MemoryFiles()
    repo = repo_of(files)
    repo.add_customer(person(1))
    files.files[f"{FOLDER}/operacion/2026-11.xlsx"] = files.files[f"{FOLDER}/catalogo.xlsx"]
    read = files.read_file
    files.read_file = lambda path: None if "operacion" in path else read(path)  # type: ignore[method-assign]
    before = list(files.writes)
    repo.invalidate()
    with pytest.raises(GitHubError):
        repo.add_customer(person(2))
    assert files.writes == before
