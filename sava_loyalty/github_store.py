"""Private-GitHub storage: the Excel database lives in a PRIVATE repo and is read/written
through the GitHub Contents API with a fine-grained token (Contents: read & write, one repo).

Writes use optimistic locking: the file's blob ``sha`` must match, otherwise GitHub answers
409/422 and the operation is retried on fresh data (no lost updates).
"""

from __future__ import annotations

import base64
import io
import json
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from .repository import TABLES, Row, _TableRepository, data_to_workbook_bytes, workbook_to_data

API = "https://api.github.com"
_REPO_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
MAX_RETRIES = 5


class GitHubError(RuntimeError):
    """Raised for API failures. Messages never include the token."""


class ConflictError(GitHubError):
    """The file changed between read and write (sha mismatch)."""


class GitHubClient(Protocol):
    def get_file(self) -> tuple[bytes, str] | None: ...
    def put_file(self, content: bytes, sha: str | None, message: str) -> str: ...
    def is_private(self) -> bool: ...


@dataclass(frozen=True)
class GitHubLocation:
    repo: str  # "owner/name"
    path: str = "data/loyalty.xlsx"
    branch: str = "main"

    def __post_init__(self) -> None:
        if not _REPO_RE.fullmatch(self.repo):
            raise ValueError("github_repo debe tener el formato 'dueño/repositorio'.")
        if self.path.startswith("/") or ".." in self.path.split("/"):
            raise ValueError("github_path no es válido.")


class HttpGitHubClient:
    """Minimal Contents-API client on urllib (no extra dependency)."""

    def __init__(self, token: str, location: GitHubLocation, timeout: float = 20) -> None:
        if not token:
            raise ValueError("Falta el token de GitHub.")
        self._token = token
        self._loc = location
        self._timeout = timeout

    def _request(self, method: str, url: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)  # noqa: S310 - fixed https host
        req.add_header("Authorization", f"Bearer {self._token}")
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "sava-fidelizacion")
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            if exc.code in (409, 422) and method == "PUT":
                raise ConflictError("El archivo cambió mientras se guardaba.") from exc
            if exc.code == 404:
                return None
            if exc.code in (401, 403):
                raise GitHubError(
                    "GitHub rechazó el token (revisa que no haya vencido y tenga permiso "
                    "'Contents: Read and write' sobre el repositorio de datos)."
                ) from exc
            raise GitHubError(f"GitHub respondió {exc.code}.") from exc
        except urllib.error.URLError as exc:
            raise GitHubError("No se pudo conectar con GitHub.") from exc

    def _contents_url(self) -> str:
        return f"{API}/repos/{self._loc.repo}/contents/{self._loc.path}"

    def get_file(self) -> tuple[bytes, str] | None:
        meta = self._request("GET", f"{self._contents_url()}?ref={self._loc.branch}")
        if meta is None:
            return None
        sha = meta["sha"]
        if meta.get("content"):
            return base64.b64decode(meta["content"]), sha
        blob = self._request("GET", f"{API}/repos/{self._loc.repo}/git/blobs/{sha}")
        if blob is None:
            raise GitHubError("No se pudo leer el archivo de datos.")
        return base64.b64decode(blob["content"]), sha

    def put_file(self, content: bytes, sha: str | None, message: str) -> str:
        body: dict[str, Any] = {
            "message": message,
            "content": base64.b64encode(content).decode(),
            "branch": self._loc.branch,
        }
        if sha:
            body["sha"] = sha
        result = self._request("PUT", self._contents_url(), body)
        return str(result["content"]["sha"])

    def is_private(self) -> bool:
        info = self._request("GET", f"{API}/repos/{self._loc.repo}")
        if info is None:
            raise GitHubError("No se encontró el repositorio de datos (¿nombre o permisos?).")
        return bool(info.get("private"))


class GitHubRepository(_TableRepository):
    """Repository backed by one .xlsx file in a private GitHub repo."""

    def __init__(self, client: GitHubClient, *, read_cache_seconds: float = 3.0) -> None:
        self._client = client
        self._lock = threading.RLock()
        self._cache_ttl = read_cache_seconds
        self._cache: tuple[float, dict[str, list[Row]]] | None = None
        with self._lock:
            if self._client.get_file() is None:
                self._client.put_file(
                    data_to_workbook_bytes({t: [] for t in TABLES}), None, "init: base de datos"
                )

    def _fresh(self) -> tuple[dict[str, list[Row]], str]:
        got = self._client.get_file()
        if got is None:
            raise GitHubError("El archivo de datos desapareció del repositorio.")
        content, sha = got
        data = workbook_to_data(io.BytesIO(content))
        self._cache = (time.monotonic(), data)
        return data, sha

    def _read(self, table: str) -> list[Row]:
        with self._lock:
            if self._cache and time.monotonic() - self._cache[0] < self._cache_ttl:
                return [dict(r) for r in self._cache[1][table]]
            return [dict(r) for r in self._fresh()[0][table]]

    def _modify(self, change: Any) -> None:
        with self._lock:
            for attempt in range(MAX_RETRIES):
                data, sha = self._fresh()
                change(data)
                try:
                    self._client.put_file(data_to_workbook_bytes(data), sha, "update: datos")
                except ConflictError:
                    if attempt == MAX_RETRIES - 1:
                        raise
                    continue
                self._cache = (time.monotonic(), data)
                return

    def _append(self, table: str, row: Row) -> None:
        self._modify(lambda data: data[table].append(dict(row)))

    def _replace(self, table: str, key: str, row: Row) -> None:
        def change(data: dict[str, list[Row]]) -> None:
            for i, existing in enumerate(data[table]):
                if existing.get("id") == key:
                    data[table][i] = dict(row)
                    return
            data[table].append(dict(row))

        self._modify(change)

    def is_private(self) -> bool:
        return self._client.is_private()
