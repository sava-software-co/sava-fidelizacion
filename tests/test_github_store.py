from __future__ import annotations

import base64
import io
import json
import urllib.error

import pytest

from sava_loyalty import github_store
from sava_loyalty.config import AppConfig, ConfigError
from sava_loyalty.github_store import (
    ConflictError,
    GitHubError,
    GitHubLocation,
    GitHubRepository,
    HttpGitHubClient,
)
from sava_loyalty.models import Customer
from tests.conftest import START


class FakeClient:
    """In-memory GitHub Contents API with sha-based optimistic locking."""

    def __init__(self, private: bool = True) -> None:
        self.file: tuple[bytes, str] | None = None
        self.version = 0
        self.private = private
        self.inject_conflicts = 0
        self.puts = 0

    def get_file(self):
        return self.file

    def put_file(self, content, sha, message):
        self.puts += 1
        if self.inject_conflicts:
            self.inject_conflicts -= 1
            raise ConflictError("stale")
        current = self.file[1] if self.file else None
        if sha != current:
            raise ConflictError("stale")
        self.version += 1
        self.file = (content, f"sha{self.version}")
        return self.file[1]

    def is_private(self) -> bool:
        return self.private


def customer(i: int = 1) -> Customer:
    return Customer(
        id=f"c{i}",
        name="=Ana",
        phone_e164=f"+57300000000{i}",
        created_at=START,
        data_consent=True,
        consent_at=START,
    )


def test_initializes_file_and_roundtrips() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    assert client.file is not None
    repo.add_customer(customer())
    again = GitHubRepository(client, read_cache_seconds=0)  # new process, same data
    assert again.list_customers()[0].name == "=Ana"
    assert repo.is_private() is True


def test_conflict_is_retried_on_fresh_data() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    client.inject_conflicts = 2
    repo.add_customer(customer())
    assert len(repo.list_customers()) == 1


def test_conflict_gives_up_after_max_retries() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    client.inject_conflicts = 99
    with pytest.raises(ConflictError):
        repo.add_customer(customer())


def test_concurrent_writer_does_not_lose_updates() -> None:
    client = FakeClient()
    a = GitHubRepository(client, read_cache_seconds=0)
    b = GitHubRepository(client, read_cache_seconds=0)
    a.add_customer(customer(1))
    b.add_customer(customer(2))
    assert {c.id for c in a.list_customers()} == {"c1", "c2"}


def test_missing_file_after_init_is_reported() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    client.file = None
    with pytest.raises(GitHubError):
        repo.list_customers()


def test_read_cache_avoids_extra_gets() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=60)
    repo.add_customer(customer())
    gets = {"n": 0}
    original = client.get_file
    client.get_file = lambda: (gets.__setitem__("n", gets["n"] + 1), original())[1]
    repo.list_customers()
    repo.list_customers()
    assert gets["n"] == 0


# ------------------------------------------------------------------ location + config
@pytest.mark.parametrize(
    "kwargs",
    [{"repo": "sin-barra"}, {"repo": "a/b", "path": "/abs"}, {"repo": "a/b", "path": "../x"}],
)
def test_location_validation(kwargs) -> None:
    with pytest.raises(ValueError):
        GitHubLocation(**kwargs)


GOOD = {"staff_pin": "1", "admin_pin": "2", "code_pepper": "p", "storage_backend": "github"}


def test_config_github() -> None:
    cfg = AppConfig.from_mapping({**GOOD, "github_repo": "org/db", "github_token": "tok"})
    assert (cfg.github_repo, cfg.github_branch, cfg.github_path) == (
        "org/db",
        "main",
        "data/loyalty.xlsx",
    )
    for bad in (
        {"github_repo": "org/db"},
        {"github_token": "t"},
        {"github_repo": "x", "github_token": "t"},
    ):
        with pytest.raises(ConfigError):
            AppConfig.from_mapping({**GOOD, **bad})


# ------------------------------------------------------------------ HTTP client
class Resp:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a) -> None:
        return None


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("u", code, "m", {}, io.BytesIO(b""))  # type: ignore[arg-type]


@pytest.fixture
def http(monkeypatch):
    calls: list[tuple[str, str, dict | None, str]] = []
    queue: list = []

    def fake_urlopen(req, timeout):
        body = json.loads(req.data) if req.data else None
        calls.append((req.get_method(), req.full_url, body, req.get_header("Authorization")))
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return Resp(item)

    monkeypatch.setattr(github_store.urllib.request, "urlopen", fake_urlopen)
    client = HttpGitHubClient("SECRET-TOKEN", GitHubLocation("org/db"), sleep=lambda _s: None)
    return client, queue, calls


def test_http_get_put_and_auth_header(http) -> None:
    client, queue, calls = http
    queue += [{"sha": "s1", "content": base64.b64encode(b"hello").decode()}]
    assert client.get_file() == (b"hello", "s1")
    assert calls[0][3] == "Bearer SECRET-TOKEN" and "ref=main" in calls[0][1]
    queue += [{"content": {"sha": "s2"}}]
    assert client.put_file(b"x", "s1", "msg") == "s2"
    assert calls[1][2]["sha"] == "s1" and calls[1][2]["branch"] == "main"
    queue += [{"content": {"sha": "s0"}}]
    client.put_file(b"x", None, "init")
    assert "sha" not in calls[2][2]


def test_http_large_file_uses_blob_api_and_404(http) -> None:
    client, queue, calls = http
    queue += [{"sha": "big", "content": ""}, {"content": base64.b64encode(b"BIG").decode()}]
    assert client.get_file() == (b"BIG", "big")
    assert calls[-1][1].endswith("/git/blobs/big")
    queue += [http_error(404), {"private": True}]  # the file is missing but the repo is there
    assert client.get_file() is None
    queue += [{"sha": "big", "content": ""}, http_error(404)]
    with pytest.raises(GitHubError):
        client.get_file()


def test_http_errors_never_leak_token(http) -> None:
    client, queue, _ = http
    for errors in ([http_error(401)], [http_error(500)] * 3):
        queue.extend(errors)
        with pytest.raises(GitHubError) as info:
            client.get_file()
        assert "SECRET-TOKEN" not in str(info.value)
    queue.append(http_error(409))
    with pytest.raises(ConflictError):
        client.put_file(b"x", "s", "m")
    queue.extend([urllib.error.URLError("down")] * 3)
    with pytest.raises(GitHubError):
        client.get_file()
    assert not queue


def test_a_repo_out_of_reach_is_an_error_not_an_empty_database(http) -> None:
    client, queue, calls = http
    queue += [http_error(404), http_error(404)]
    with pytest.raises(GitHubError):
        client.get_file()
    queue += [http_error(404), http_error(404)]
    with pytest.raises(GitHubError):
        client.list_folder()
    assert all(c[0] == "GET" for c in calls)  # nothing was created on top


def test_going_too_fast_is_not_reported_as_a_bad_token(http) -> None:
    client, queue, _ = http
    slow = urllib.error.HTTPError("u", 403, "m", {"retry-after": "60"}, io.BytesIO(b""))  # type: ignore[arg-type]
    queue += [slow, http_error(429), http_error(403)]
    for expected in ("pausa", "pausa", "token"):
        with pytest.raises(GitHubError, match=expected):
            client.get_file()


def test_a_save_that_failed_is_not_shown_as_saved() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=60)

    def down(*_):
        raise GitHubError("sin conexión")

    original, client.put_file = client.put_file, down
    with pytest.raises(GitHubError):
        repo.add_customer(customer())
    client.put_file = original
    assert repo.list_customers() == []


def test_http_is_private_and_requires_token(http) -> None:
    client, queue, _ = http
    queue += [{"private": True}, {"private": False}, http_error(404)]
    assert client.is_private() is True
    assert client.is_private() is False
    with pytest.raises(GitHubError):
        client.is_private()
    with pytest.raises(ValueError):
        HttpGitHubClient("", GitHubLocation("a/b"))


def test_invalidate_drops_the_read_cache() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=3600)
    writer = GitHubRepository(client, read_cache_seconds=0)
    assert repo.list_customers() == []
    writer.add_customer(customer())  # another process writes
    assert repo.list_customers() == []  # still cached
    repo.invalidate()
    assert [c.id for c in repo.list_customers()] == ["c1"]


class EtagResp(Resp):
    def __init__(self, payload, etag: str) -> None:
        super().__init__(payload)
        self.headers = {"ETag": etag}


def test_unchanged_file_costs_a_304_not_a_download(http) -> None:
    client, queue, calls = http
    body = {"sha": "s1", "content": base64.b64encode(b"hello").decode()}
    import sava_loyalty.github_store as gs

    real = gs.urllib.request.urlopen
    sent: list[str | None] = []

    def with_etag(req, timeout):
        sent.append(req.get_header("If-none-match"))
        if len(sent) == 1:
            return EtagResp(body, '"v1"')
        if len(sent) == 2:
            raise urllib.error.HTTPError("u", 304, "m", {}, io.BytesIO(b""))  # type: ignore[arg-type]
        return EtagResp({"sha": "s2", "content": base64.b64encode(b"new").decode()}, '"v2"')

    gs.urllib.request.urlopen = with_etag
    try:
        assert client.get_file() == (b"hello", "s1")
        assert client.get_file() == (b"hello", "s1")  # 304: same bytes, nothing downloaded
        assert client.get_file() == (b"new", "s2")
    finally:
        gs.urllib.request.urlopen = real
    assert sent == [None, '"v1"', '"v1"']
    assert not calls


def test_304_without_a_cached_file_is_an_error(http) -> None:
    client, queue, _ = http
    queue.append(http_error(304))
    with pytest.raises(GitHubError):
        client.get_file()


def test_workbook_is_parsed_once_per_version(monkeypatch) -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    parses: list[int] = []
    real = github_store.workbook_to_data

    def counting(buf):
        parses.append(1)
        return real(buf)

    monkeypatch.setattr(github_store, "workbook_to_data", counting)
    repo.add_customer(customer())
    before = len(parses)
    for _ in range(5):
        repo.list_customers()
    assert len(parses) == before  # what was just saved is reused, never parsed again
    # a failed save must not leave half-made changes in the shared parsed copy
    client.inject_conflicts = 99
    with pytest.raises(ConflictError):
        repo.add_customer(customer(2))
    assert len(repo.list_customers()) == 1


def test_list_folder_returns_files_only_and_a_missing_folder_is_empty(http) -> None:
    client, queue, calls = http
    queue += [
        [
            {"type": "file", "path": "negocios/a/catalogo.xlsx", "sha": "s1"},
            {"type": "dir", "path": "negocios/a/operacion", "sha": "d"},
        ],
        http_error(404),
        {"private": True},
        {"message": "es un archivo, no una carpeta"},
    ]
    assert client.list_folder() == {"negocios/a/catalogo.xlsx": "s1"}
    assert client.list_folder() == {}  # 404: the folder does not exist yet
    assert client.list_folder() == {}  # a file where a folder was expected
    assert all(c[0] == "GET" for c in calls)


def test_unchanged_folder_costs_a_304(http, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _, _ = http
    sent: list[str | None] = []

    def fake(req, timeout):
        sent.append(req.get_header("If-none-match"))
        if len(sent) == 1:
            return EtagResp([{"type": "file", "path": "f/a.xlsx", "sha": "s1"}], '"v1"')  # type: ignore[arg-type]
        raise urllib.error.HTTPError("u", 304, "m", {}, io.BytesIO(b""))  # type: ignore[arg-type]

    monkeypatch.setattr(github_store.urllib.request, "urlopen", fake)
    assert client.list_folder() == {"f/a.xlsx": "s1"}
    assert client.list_folder() == {"f/a.xlsx": "s1"}  # 304: the same listing, nothing downloaded
    assert sent == [None, '"v1"']


def test_delete_file_sends_the_sha_counts_as_a_write_and_reports_conflicts(http) -> None:
    from sava_loyalty.write_meter import WriteMeter
    from tests.conftest import FrozenClock

    _, queue, calls = http
    meter = WriteMeter(FrozenClock())
    client = HttpGitHubClient(
        "SECRET-TOKEN",
        GitHubLocation("org/db", "negocios/a/operacion/2026-11.xlsx"),
        meter=meter,
        sleep=lambda _s: None,
    )
    queue += [{"commit": {}}, http_error(409)]
    client.delete_file("s1", "limpia mes vacío")
    assert (
        calls[0][0] == "DELETE" and calls[0][2]["sha"] == "s1" and calls[0][2]["branch"] == "main"
    )
    with pytest.raises(ConflictError):
        client.delete_file("s1", "otra vez")
    assert meter.last_hour("org/db") == 2


# ------------------------------------------------------------------ short hiccups (retry.py)
def test_reads_retry_short_hiccups_then_succeed(http) -> None:
    client, queue, calls = http
    queue += [http_error(502), TimeoutError("slow"), {"sha": "s1", "content": "aGk="}]
    assert client.get_file() == (b"hi", "s1")
    assert len(calls) == 3 and not queue


def test_reads_do_not_retry_real_errors(http) -> None:
    client, queue, calls = http
    queue += [http_error(401), {"sha": "never"}]
    with pytest.raises(GitHubError, match="token"):
        client.get_file()
    assert len(calls) == 1  # a bad token is reported at once, not hidden behind retries


def test_a_save_that_failed_midway_is_not_sent_twice_when_it_landed(http) -> None:
    client, queue, calls = http
    landed = github_store.git_blob_sha(b"nuevo")
    queue += [http_error(504), {"sha": landed}]  # PUT failed, but GitHub has the new version
    assert client.put_file(b"nuevo", "s1", "m") == landed
    assert [c[0] for c in calls] == ["PUT", "GET"]


def test_a_save_that_did_not_land_is_sent_again(http) -> None:
    client, queue, calls = http
    queue += [ConnectionResetError("cut"), {"sha": "s1"}, {"content": {"sha": "s2"}}]
    assert client.put_file(b"nuevo", "s1", "m") == "s2"
    assert [c[0] for c in calls] == ["PUT", "GET", "PUT"]
    queue += [http_error(503), http_error(404), {"content": {"sha": "s0"}}]  # new file
    assert client.put_file(b"x", None, "init") == "s0"


def test_a_save_raced_by_someone_else_is_a_conflict_not_an_overwrite(http) -> None:
    client, queue, calls = http
    queue += [http_error(500), {"sha": "otro"}]
    with pytest.raises(ConflictError):
        client.put_file(b"nuevo", "s1", "m")
    assert [c[0] for c in calls] == ["PUT", "GET"]


def test_a_save_gives_up_after_the_bounded_attempts(http) -> None:
    client, queue, calls = http
    queue += [http_error(503), {"sha": "s1"}] * 3
    with pytest.raises(github_store.TransientGitHubError):
        client.put_file(b"nuevo", "s1", "m")
    assert [c[0] for c in calls].count("PUT") == 3 and not queue


def test_a_save_whose_check_also_fails_stops_without_resending(http) -> None:
    client, queue, calls = http
    queue += [http_error(502)] + [http_error(502)] * 3
    with pytest.raises(GitHubError):
        client.put_file(b"nuevo", "s1", "m")
    assert [c[0] for c in calls].count("PUT") == 1  # state unknown: never guess


def test_a_delete_that_landed_or_not_is_handled(http) -> None:
    client, queue, calls = http
    queue += [http_error(500), http_error(404)]  # it was deleted despite the error
    client.delete_file("s1", "m")
    queue += [http_error(500), {"sha": "s1"}, {"commit": {}}]  # still there: delete again
    client.delete_file("s1", "m")
    assert [c[0] for c in calls] == ["DELETE", "GET", "DELETE", "GET", "DELETE"]


def test_git_blob_sha_matches_git() -> None:
    assert github_store.git_blob_sha(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
    assert github_store.git_blob_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"
