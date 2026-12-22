"""One business's workbook split by month (opt-in), so a save only rewrites what changed.

A business stored as one .xlsx rewrites its whole history on every stamp, so the size of each save grows with
every stamp ever given. Split by month the data lives in a folder of the data repository:

    <folder>/catalogo.xlsx            businesses, rules and customers (change rarely)
    <folder>/operacion/YYYY-MM.xlsx   stamps, auth codes and redemptions of that month (Bogotá)

``PartitionedClient`` speaks the same ``GitHubClient`` protocol as the single-file client, so the repository and the
rest of the app keep seeing ONE workbook. A save compares a content fingerprint per file and writes only the files
that changed, almost always the current month. A business still stored as one file is read as before and split on
its first save. Nothing here imports Streamlit.
"""

from __future__ import annotations

import hashlib
import io
import json
import threading
from typing import Protocol

from .clock import from_iso, to_bogota
from .github_store import GitHubError, GitHubLocation, HttpGitHubClient
from .repository import TABLES, Data, data_to_workbook_bytes, workbook_to_data
from .write_meter import WriteMeter

COLD_TABLES = ("businesses", "rules", "customers")
HOT_TABLES = ("stamps", "auth_codes", "redemptions")
CATALOG = "catalogo"
NO_DATE = "0000-00"


class FileStore(Protocol):
    """The few file operations the partition needs (GitHub in production, memory in tests)."""

    def list_files(self, folder: str) -> dict[str, str]: ...
    def read_file(self, path: str) -> tuple[bytes, str] | None: ...
    def write_file(self, path: str, content: bytes, sha: str | None, message: str) -> str: ...
    def delete_file(self, path: str, sha: str, message: str) -> None: ...
    def is_private(self) -> bool: ...


def month_of(created_at: object) -> str:
    """``YYYY-MM`` of an ISO timestamp, in Bogotá time. Anything unreadable goes to ``0000-00``."""
    try:
        return to_bogota(from_iso(str(created_at))).strftime("%Y-%m")
    except (ValueError, TypeError):
        return NO_DATE


def split(data: Data) -> dict[str, Data]:
    """``{'catalogo': cold tables, '2026-12': hot tables of that month, ...}``; months without rows are absent."""
    parts: dict[str, Data] = {CATALOG: {t: list(data.get(t, [])) for t in COLD_TABLES}}
    for table in HOT_TABLES:
        for row in data.get(table, []):
            month = month_of(row.get("created_at"))
            parts.setdefault(month, {t: [] for t in HOT_TABLES})[table].append(row)
    return parts


def _is_empty(part: Data) -> bool:
    return not any(part.get(t) for t in part)


def fingerprint(part: Data) -> str:
    """Hash of the content (the .xlsx bytes carry dates and never repeat), independent of row order inside a sheet."""
    h = hashlib.sha256()
    for table in TABLES:
        rows = part.get(table)
        if not rows:
            continue
        h.update(table.encode())
        for line in sorted(json.dumps(r, sort_keys=True, default=str) for r in rows):
            h.update(line.encode())
    return h.hexdigest()


class PartitionedClient:
    """``GitHubClient`` over a folder of monthly files (see the module docstring)."""

    def __init__(self, files: FileStore, folder: str, legacy_path: str | None = None) -> None:
        self._files = files
        self.folder = folder.strip("/")
        self._legacy = legacy_path  # single-file workbook of an earlier format: read only
        self._state: dict[
            str, tuple[str, str]
        ] = {}  # path -> (sha in the cloud, fingerprint published)
        self._merged: tuple[bytes, str] | None = None  # (workbook, token) of the state we know
        self._lock = threading.RLock()

    def _path(self, part: str) -> str:
        return (
            f"{self.folder}/{CATALOG}.xlsx"
            if part == CATALOG
            else f"{self.folder}/operacion/{part}.xlsx"
        )

    def _part(self, path: str) -> str:
        return (
            CATALOG
            if path.endswith(f"/{CATALOG}.xlsx")
            else path.rsplit("/", 1)[1].removesuffix(".xlsx")
        )

    def _token(self) -> str:
        raw = "|".join(f"{p}:{sha}" for p, (sha, _) in sorted(self._state.items()))
        return "p-" + hashlib.sha1(raw.encode()).hexdigest()[:16]  # noqa: S324 - a label, not security

    def _in_cloud(self) -> dict[str, str]:
        found = dict(self._files.list_files(f"{self.folder}/operacion"))
        found.update(
            {
                p: s
                for p, s in self._files.list_files(self.folder).items()
                if p.endswith(f"/{CATALOG}.xlsx")
            }
        )
        return found

    def get_file(self) -> tuple[bytes, str] | None:
        with self._lock:
            listed = self._in_cloud()
            if not listed:
                return self._legacy_file()
            known = {p: sha for p, (sha, _) in self._state.items()}
            if self._merged is not None and known == listed:
                return self._merged  # nothing changed since we last looked: no file is read again
            self._state = {}
            tables: Data = {t: [] for t in TABLES}
            for path in sorted(listed):
                got = self._files.read_file(path)
                if (
                    got is None
                ):  # listed but unreadable: an incomplete history must never be saved over
                    self._merged = None
                    raise GitHubError(
                        "No se pudo leer completa la base de datos. Intenta de nuevo."
                    )
                content, sha = got
                part = workbook_to_data(io.BytesIO(content))
                kept = COLD_TABLES if self._part(path) == CATALOG else HOT_TABLES
                part = {t: part.get(t, []) for t in kept}
                self._state[path] = (sha, fingerprint(part))
                for table, rows in part.items():
                    tables[table].extend(rows)
            self._merged = (data_to_workbook_bytes(tables), self._token())
            return self._merged

    def _legacy_file(self) -> tuple[bytes, str] | None:
        """A business created as one file: read it; the first save splits it into months."""
        self._state, self._merged = {}, None
        if not self._legacy:
            return None
        got = self._files.read_file(self._legacy)
        return None if got is None else (got[0], self._token())

    def put_file(self, content: bytes, sha: str | None, message: str) -> str:
        """Publish only the files whose content changed. ``sha`` is just a mark: each file carries its own."""
        with self._lock:
            parts = split(workbook_to_data(io.BytesIO(content)))
            dest = {self._path(p): d for p, d in parts.items() if p == CATALOG or not _is_empty(d)}
            for path in sorted(dest):
                part = dest[path]
                new_fp = fingerprint(part)
                cloud_sha, published = self._state.get(path, (None, ""))
                if new_fp == published:
                    continue
                new_sha = self._files.write_file(
                    path, data_to_workbook_bytes(part), cloud_sha, message
                )
                self._state[path] = (new_sha, new_fp)
            for path in sorted(set(self._state) - set(dest)):  # months that ended up with no rows
                cloud_sha, _ = self._state[path]
                self._files.delete_file(path, cloud_sha, message)
                del self._state[path]
            self._merged = (content, self._token())
            return self._merged[1]

    def is_private(self) -> bool:
        return self._files.is_private()


class HttpFileStore:
    """``FileStore`` over the GitHub Contents API (one conditional-request client per path)."""

    def __init__(
        self, token: str, repo: str, branch: str = "main", meter: WriteMeter | None = None
    ) -> None:
        self._token, self._repo, self._branch, self._meter = token, repo, branch, meter
        self._clients: dict[str, HttpGitHubClient] = {}
        self._lock = threading.Lock()

    def _client(self, path: str) -> HttpGitHubClient:
        with self._lock:
            if path not in self._clients:
                location = GitHubLocation(self._repo, path, self._branch)
                self._clients[path] = HttpGitHubClient(self._token, location, meter=self._meter)
            return self._clients[path]

    def list_files(self, folder: str) -> dict[str, str]:
        return self._client(folder).list_folder()

    def read_file(self, path: str) -> tuple[bytes, str] | None:
        return self._client(path).get_file()

    def write_file(self, path: str, content: bytes, sha: str | None, message: str) -> str:
        return self._client(path).put_file(content, sha, message)

    def delete_file(self, path: str, sha: str, message: str) -> None:
        self._client(path).delete_file(sha, message)

    def is_private(self) -> bool:
        return self._client(".").is_private()
