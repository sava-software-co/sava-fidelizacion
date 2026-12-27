"""Bounded retry with backoff (sava_loyalty.retry)."""

from __future__ import annotations

import pytest

from sava_loyalty import retry


class Flaky(Exception):
    pass


def test_delay_doubles_with_jitter_and_is_capped() -> None:
    assert retry.delay_for(0, jitter=1.0) == pytest.approx(0.4)
    assert retry.delay_for(1, jitter=1.0) == pytest.approx(0.8)
    assert retry.delay_for(1, jitter=0.0) == pytest.approx(0.4)
    assert retry.delay_for(30, jitter=1.0) == retry.MAX_DELAY
    assert retry.delay_for(-3, jitter=5.0) == pytest.approx(0.4)  # out-of-range inputs clamp


def test_retry_call_retries_transient_errors_then_returns() -> None:
    waits: list[float] = []
    answers = [Flaky(), Flaky(), "ok"]

    def fn():
        item = answers.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    out = retry.retry_call(
        fn,
        is_transient=lambda e: isinstance(e, Flaky),
        sleep=waits.append,
        jitter=lambda: 1.0,
    )
    assert out == "ok" and waits == [pytest.approx(0.4), pytest.approx(0.8)]


def test_retry_call_gives_up_after_attempts_and_raises_the_last_error() -> None:
    calls = []

    def fn():
        calls.append(1)
        raise Flaky(len(calls))

    with pytest.raises(Flaky) as info:
        retry.retry_call(fn, is_transient=lambda e: True, attempts=2, sleep=lambda _s: None)
    assert len(calls) == 2 and info.value.args == (2,)


def test_retry_call_never_retries_other_errors() -> None:
    calls = []

    def fn():
        calls.append(1)
        raise KeyError("bug")

    with pytest.raises(KeyError):
        retry.retry_call(fn, is_transient=lambda e: isinstance(e, Flaky), sleep=lambda _s: None)
    assert len(calls) == 1
    assert retry.retry_call(lambda: 5, is_transient=lambda e: True, attempts=0) == 5
