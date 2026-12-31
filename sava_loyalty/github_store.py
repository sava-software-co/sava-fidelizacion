"""Private-GitHub storage: the Excel database lives in a PRIVATE repo and is read/written
through the GitHub Contents API with a fine-grained token (Contents: read & write, one repo).

Writes use optimistic locking: the file's blob ``sha`` must match, otherwise GitHub answers
409/422 and the operation is retried on fresh data (no lost updates).

Short hiccups (GitHub 500/502/503/504, a timeout, a dropped connection) are retried a few times
with backoff (``retry.py``). A save is never sent twice blindly: after a failed save the client
reads the file again and only repeats the save when the file still has the old version. If the
save did land, its new version is returned; if somebody else saved in between, the usual conflict
error is raised so the repository re-applies the change on fresh data.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from .models import RowMixin
from .repository import (
    TABLES,
    Data,
    Row,
    _WholeFileRepository,
    data_to_workbook_bytes,
    workbook_to_data,
)
from .retry import DEFAULT_ATTEMPTS, TRANSIENT_STATUS, delay_for, retry_call
from .tenants import StoreConflictError, backoff
from .write_meter import WriteMeter

API = "https://api.github.com"
_REPO_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
MAX_RETRIES = 5
NOT_MODIFIED = object()  # sentinel: GitHub answered 304, the file did not change


class GitHubError(RuntimeError):
    """Raised for API failures. Messages never include the token."""


class ConflictError(GitHubError, StoreConflictError):
    """The file changed between read and write (sha mismatch)."""


class TransientGitHubError(GitHubError):
    """A short hiccup (5xx, timeout, dropped connection): worth trying again in a moment."""

    transient = True


def _is_transient(exc: BaseException) -> bool:
    return isinstance(exc, TransientGitHubError)


def git_blob_sha(content: bytes) -> str:
    """The ``sha`` GitHub gives a file with exactly these bytes (git blob hash)."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()  # noqa: S324 - git id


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


def _is_rate_limit(exc: urllib.error.HTTPError) -> bool:
    """403/429 for going too fast is not a bad token: telling them apart avoids changing a good one."""
    headers = exc.headers or {}
    return exc.code == 429 or (
        exc.code == 403
        and (headers.get("x-ratelimit-remaining") == "0" or headers.get("retry-after") is not None)
    )


class HttpGitHubClient:
    """Minimal Contents-API client on urllib (no extra dependency)."""

    def __init__(
        self,
        token: str,
        location: GitHubLocation,
        timeout: float = 20,
        meter: WriteMeter | None = None,
        *,
        attempts: int = DEFAULT_ATTEMPTS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not token:
            raise ValueError("Falta el token de GitHub.")
        self._token = token
        self._loc = location
        self._timeout = timeout
        self._attempts = max(1, int(attempts))
        self._sleep = sleep
        self._meter = meter  # counts every write attempt (see write_meter.py)
        # Last file seen + its ETag: an unchanged file then costs a tiny 304 answer
        # instead of downloading the whole workbook again (and 304s don't spend rate limit).
        self._etag: str | None = None
        self._last: tuple[bytes, str] | None = None
        self._list_etag: str | None = None  # same idea for a folder listing
        self._list_last: dict[str, str] | None = None
        self._repo_seen = False

    def _check_repo(self) -> None:
        """GitHub also answers 404 for a repo the token cannot see: that is NOT an empty database."""
        if not self._repo_seen:
            self.is_private()  # raises when the repository itself is out of reach
            self._repo_seen = True

    def _request(
        self,
        method: str,
        url: str,
        body: dict[str, Any] | None = None,
        *,
        etag: str | None = None,
        meta: dict[str, str] | None = None,
    ) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)  # noqa: S310 - fixed https host
        req.add_header("Authorization", f"Bearer {self._token}")
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "sava-fidelizacion")
        if etag:
            req.add_header("If-None-Match", etag)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310
                if meta is not None:
                    headers = getattr(resp, "headers", None)
                    meta["etag"] = (headers.get("ETag") if headers else None) or ""
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and etag:
                return NOT_MODIFIED
            if exc.code in (409, 422) and method in ("PUT", "DELETE"):
                raise ConflictError("El archivo cambió mientras se guardaba.") from exc
            if exc.code == 404:
                return None
            if _is_rate_limit(exc):
                raise GitHubError(
                    "GitHub pidió una pausa por muchas solicitudes. Espera un minuto e intenta de nuevo."
                ) from exc
            if exc.code in (401, 403):
                raise GitHubError(
                    "GitHub rechazó el token (revisa que no haya vencido y tenga permiso "
                    "'Contents: Read and write' sobre el repositorio de datos)."
                ) from exc
            if exc.code in TRANSIENT_STATUS:
                raise TransientGitHubError(
                    f"GitHub respondió {exc.code}. Intenta de nuevo en un momento."
                ) from exc
            raise GitHubError(f"GitHub respondió {exc.code}.") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise TransientGitHubError("No se pudo conectar con GitHub.") from exc

    def _get(self, url: str, *, etag: str | None = None, meta: dict[str, str] | None = None) -> Any:
        """GET with a few retries on short hiccups (reading twice never changes anything)."""
        return retry_call(
            lambda: self._request("GET", url, etag=etag, meta=meta),
            is_transient=_is_transient,
            attempts=self._attempts,
            sleep=self._sleep,
        )

    def _current_sha(self) -> str | None:
        """Version of the file right now, read fresh (no cache); ``None`` when it is missing."""
        meta = self._get(f"{self._contents_url()}?ref={self._loc.branch}")
        return str(meta["sha"]) if isinstance(meta, dict) and meta.get("sha") else None

    def _write(self, method: str, body: dict[str, Any], base_sha: str | None, landed: str | None):
        """Send a PUT/DELETE; after a hiccup, look at the file before deciding to send it again.

        ``landed`` is the version the file has once this write took effect (``None`` for a
        delete). Returns the API answer, or ``None`` when the write is found to have landed.
        """
        for attempt in range(self._attempts):
            if self._meter is not None:
                self._meter.record(self._loc.repo, self._loc.path)
            try:
                return self._request(method, self._contents_url(), body)
            except TransientGitHubError:
                now = self._current_sha()  # a failure here propagates: state unknown, stop
                if now == landed:
                    return None  # it did land: never send it twice
                if now != base_sha:
                    raise ConflictError("El archivo cambió mientras se guardaba.") from None
                if attempt == self._attempts - 1:
                    raise
                self._sleep(delay_for(attempt))
        raise AssertionError("unreachable")  # pragma: no cover - the loop returns or raises

    def _contents_url(self) -> str:
        return f"{API}/repos/{self._loc.repo}/contents/{self._loc.path}"

    def get_file(self) -> tuple[bytes, str] | None:
        headers: dict[str, str] = {}
        etag = self._etag if self._last else None
        meta = self._get(f"{self._contents_url()}?ref={self._loc.branch}", etag=etag, meta=headers)
        if meta is NOT_MODIFIED and self._last:
            return self._last
        if meta is None:
            self._check_repo()
            self._etag, self._last = None, None
            return None
        sha = meta["sha"]
        if meta.get("content"):
            content = base64.b64decode(meta["content"])
        else:
            blob = self._get(f"{API}/repos/{self._loc.repo}/git/blobs/{sha}")
            if blob is None:
                raise GitHubError("No se pudo leer el archivo de datos.")
            content = base64.b64decode(blob["content"])
        self._etag = headers.get("etag") or None
        self._last = (content, sha)
        return self._last

    def put_file(self, content: bytes, sha: str | None, message: str) -> str:
        body: dict[str, Any] = {
            "message": message,
            "content": base64.b64encode(content).decode(),
            "branch": self._loc.branch,
        }
        if sha:
            body["sha"] = sha
        new_sha = git_blob_sha(content)
        result = self._write("PUT", body, sha, new_sha)
        return new_sha if result is None else str(result["content"]["sha"])

    def list_folder(self) -> dict[str, str]:
        """Files directly inside this location's path (a folder) as ``{path: sha}``; a missing folder is empty."""
        headers: dict[str, str] = {}
        etag = self._list_etag if self._list_last is not None else None
        meta = self._get(f"{self._contents_url()}?ref={self._loc.branch}", etag=etag, meta=headers)
        if meta is NOT_MODIFIED and self._list_last is not None:
            return dict(self._list_last)
        if meta is None:
            self._check_repo()
        if not isinstance(meta, list):
            self._list_etag, self._list_last = None, {}
            return {}
        found = {
            e["path"]: e["sha"] for e in meta if isinstance(e, dict) and e.get("type") == "file"
        }
        self._list_etag, self._list_last = headers.get("etag") or None, found
        return dict(found)

    def delete_file(self, sha: str, message: str) -> None:
        """Delete this location's file (counts as a write)."""
        self._write(
            "DELETE", {"message": message, "sha": sha, "branch": self._loc.branch}, sha, None
        )

    def is_private(self) -> bool:
        info = self._get(f"{API}/repos/{self._loc.repo}")
        if info is None:
            raise GitHubError("No se encontró el repositorio de datos (¿nombre o permisos?).")
        return bool(info.get("private"))


@dataclass
class _Snapshot:
    """The workbook as last read or saved. Never edited in place: a save builds a new one."""

    sha: str
    data: Data
    read_at: float  # when GitHub last confirmed this content
    checked_at: float  # when we last asked (or decided to wait before asking again)
    models: dict[str, list[Any]] = field(default_factory=dict)  # rows already parsed, per table


REVALIDATE_FACTOR = 8  # up to ttl * this: show what we have now and check GitHub in the background
MAX_OUTAGE_SECONDS = 600.0  # while GitHub is down, keep showing the last good read this long
PRIVATE_CHECK_SECONDS = 600.0


class GitHubRepository(_WholeFileRepository):
    """Repository backed by one .xlsx file in a private GitHub repo.

    Reads come from memory and never wait for a save in progress. Saves are always confirmed by
    GitHub before anything is shown as saved: the first try is made on the version in memory (the
    ``sha`` proves nobody changed it) and, on a conflict, repeated on fresh data.
    """

    def __init__(self, client: GitHubClient, *, read_cache_seconds: float = 15.0) -> None:
        self._client = client
        self._lock = threading.RLock()  # held while talking to GitHub
        self._ttl = read_cache_seconds
        self._snap: _Snapshot | None = None
        self._must_read = True  # the next read or save has to ask GitHub first
        self._refreshing = threading.Lock()
        self._private_until = 0.0
        with self._lock:
            if self._client.get_file() is None:
                self._client.put_file(
                    data_to_workbook_bytes({t: [] for t in TABLES}), None, "init: base de datos"
                )

    # -- reads ------------------------------------------------------------------------
    def _fresh(self) -> _Snapshot:
        """Ask GitHub now. Call with the lock held."""
        got = self._client.get_file()
        if got is None:
            raise GitHubError("El archivo de datos desapareció del repositorio.")
        content, sha = got
        now = time.monotonic()
        snap = self._snap
        if snap is not None and snap.sha == sha:  # same version: nothing to parse again
            snap.read_at = snap.checked_at = now
        else:
            snap = _Snapshot(sha, workbook_to_data(io.BytesIO(content)), now, now)
            self._snap = snap
        self._must_read = False
        return snap

    def _current(self) -> _Snapshot:
        snap = self._snap
        if snap is not None and not self._must_read:
            age = time.monotonic() - snap.checked_at
            if age < self._ttl:
                return snap
            if age < self._ttl * REVALIDATE_FACTOR:
                self._refresh_soon()
                return snap
        with self._lock:
            newer = self._snap
            if newer is not None and newer is not snap and not self._must_read:
                return newer  # someone else read or saved while we waited
            try:
                return self._fresh()
            except TransientGitHubError:
                now = time.monotonic()
                if snap is None or self._ttl <= 0 or now - snap.read_at > MAX_OUTAGE_SECONDS:
                    raise
                snap.checked_at = now  # GitHub is down: show the last good read, ask again later
                return snap

    def _refresh_soon(self) -> None:
        """Check GitHub in a background thread (one at a time), so nobody waits for it."""
        if not self._refreshing.acquire(blocking=False):
            return

        def work() -> None:
            try:
                with self._lock:
                    self._fresh()
            except GitHubError:
                pass  # the next read that needs GitHub reports the problem
            finally:
                self._refreshing.release()

        threading.Thread(target=work, name="sava-refresh", daemon=True).start()

    def invalidate(self) -> None:
        """Make the next read ask GitHub, so it sees changes made elsewhere (refresh button)."""
        self._must_read = True

    def _read(self, table: str) -> list[Row]:
        return [dict(r) for r in self._current().data[table]]

    def _all(self, table: str, cls: type[RowMixin]) -> list[Any]:
        snap = self._current()
        models = snap.models.get(table)
        if models is None:  # models are frozen, so every page can share them
            models = [cls.from_row(r) for r in snap.data[table] if r.get("id") not in (None, "")]
            snap.models[table] = models
        return list(models)

    # -- saves ------------------------------------------------------------------------
    def _modify(self, change: Callable[[Data], None]) -> None:
        """Apply ``change`` and save it as ONE commit (retried on fresh data on conflicts)."""
        with self._lock:
            for attempt in range(MAX_RETRIES):
                known = self._snap
                base = (
                    known
                    if attempt == 0 and known is not None and not self._must_read
                    else self._fresh()
                )
                data = _copy(base.data)  # readers keep seeing the saved version meanwhile
                change(data)
                try:
                    sha = self._client.put_file(
                        data_to_workbook_bytes(data), base.sha, "update: datos"
                    )
                except ConflictError:
                    self._must_read = True
                    if attempt == MAX_RETRIES - 1:
                        raise
                    backoff(attempt)
                    continue
                except BaseException:
                    self._must_read = True  # state unknown: look before the next read or save
                    raise
                now = time.monotonic()
                self._snap = _Snapshot(sha, data, now, now)
                self._must_read = False
                return

    def is_private(self) -> bool:
        """A private repository is asked again every few minutes; a public one, every time."""
        if time.monotonic() < self._private_until:
            return True
        private = self._client.is_private()
        if private:
            self._private_until = time.monotonic() + PRIVATE_CHECK_SECONDS
        return private


def _copy(data: Data) -> Data:
    return {table: [dict(r) for r in rows] for table, rows in data.items()}
