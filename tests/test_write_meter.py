"""Writes-per-hour meter: window, levels, bounds and the GitHub client hook."""

from __future__ import annotations

import json
import threading

import pytest

from sava_loyalty import github_store
from sava_loyalty.github_store import ConflictError, GitHubLocation, HttpGitHubClient
from sava_loyalty.write_meter import LIMIT_AT, WARN_AT, WriteMeter, level_for
from tests.conftest import FrozenClock


def test_counts_by_repo_and_file_and_sorts_busiest_first(clock: FrozenClock) -> None:
    meter = WriteMeter(clock)
    for _ in range(3):
        meter.record("org/datos", "negocios/a.xlsx")
    meter.record("org/datos", "negocios/b.xlsx")
    meter.record("org/otro", "x.xlsx")
    stats = meter.stats()
    assert [s.repo for s in stats] == ["org/datos", "org/otro"]
    assert stats[0].total == 4
    assert list(stats[0].by_path.items()) == [("negocios/a.xlsx", 3), ("negocios/b.xlsx", 1)]
    assert meter.last_hour() == 5
    assert meter.last_hour("org/otro") == 1
    assert meter.last_hour("org/nada") == 0


def test_only_the_last_hour_counts(clock: FrozenClock) -> None:
    meter = WriteMeter(clock)
    meter.record("org/datos", "a.xlsx")
    clock.advance(minutes=59)
    meter.record("org/datos", "a.xlsx")
    assert meter.last_hour() == 2
    clock.advance(minutes=2)  # the first write is now 61 minutes old
    assert meter.last_hour() == 1
    clock.advance(hours=2)
    assert meter.stats() == []


def test_levels_follow_the_thresholds() -> None:
    assert level_for(0) == "ok"
    assert level_for(WARN_AT - 1) == "ok"
    assert level_for(WARN_AT) == "warn"
    assert level_for(LIMIT_AT - 1) == "warn"
    assert level_for(LIMIT_AT) == "limit"
    assert WARN_AT < LIMIT_AT < 500  # GitHub documents ~500 content-creating requests per hour


def test_stats_report_the_level_of_each_repo(clock: FrozenClock) -> None:
    meter = WriteMeter(clock)
    for _ in range(WARN_AT):
        meter.record("org/lleno", "a.xlsx")
    meter.record("org/vacio", "a.xlsx")
    levels = {s.repo: s.level for s in meter.stats()}
    assert levels == {"org/lleno": "warn", "org/vacio": "ok"}


def test_memory_is_bounded(clock: FrozenClock) -> None:
    meter = WriteMeter(clock)
    for _ in range(6000):
        meter.record("org/datos", "a.xlsx")
    assert meter.last_hour() == 5000


def test_is_thread_safe(clock: FrozenClock) -> None:
    meter = WriteMeter(clock)

    def work() -> None:
        for _ in range(200):
            meter.record("org/datos", "a.xlsx")

    threads = [threading.Thread(target=work) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert meter.last_hour() == 1600


class _Resp:
    def __init__(self, payload: dict) -> None:
        self._payload = payload
        self.headers: dict[str, str] = {}

    def read(self) -> bytes:
        return json.dumps(self._payload).encode()

    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_github_client_counts_every_write_attempt_but_not_reads(
    monkeypatch: pytest.MonkeyPatch, clock: FrozenClock
) -> None:
    answers: list = [{"sha": "s1", "content": ""}, {"content": {"sha": "s2"}}]

    def fake_urlopen(req, timeout):  # noqa: ARG001
        item = answers.pop(0)
        if isinstance(item, Exception):
            raise item
        return _Resp(item)

    monkeypatch.setattr(github_store.urllib.request, "urlopen", fake_urlopen)
    meter = WriteMeter(clock)
    client = HttpGitHubClient("t0ken", GitHubLocation("org/datos", "negocios/a.xlsx"), meter=meter)
    client._request("GET", "https://api.github.com/repos/org/datos")  # a read
    assert meter.last_hour() == 0
    assert client.put_file(b"x", "s1", "msg") == "s2"
    assert meter.stats()[0].by_path == {"negocios/a.xlsx": 1}

    import urllib.error

    answers.append(urllib.error.HTTPError("u", 409, "conflict", {}, None))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        client.put_file(b"x", "s1", "msg")
    assert meter.last_hour() == 2  # a retried write is one more request


def test_github_client_works_without_a_meter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        github_store.urllib.request,
        "urlopen",
        lambda req, timeout: _Resp({"content": {"sha": "z"}}),
    )
    client = HttpGitHubClient("t0ken", GitHubLocation("org/datos"))
    assert client.put_file(b"x", None, "init") == "z"
