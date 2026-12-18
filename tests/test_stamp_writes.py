"""Phase 1: a stamp is one write, and stale codes are cleaned up without extra writes."""

from __future__ import annotations

import dataclasses
from datetime import timedelta

import pytest

from sava_loyalty.codes import STALE_CODE_GRACE, build_auth_code, stale_code_ids
from sava_loyalty.github_store import GitHubRepository
from sava_loyalty.models import Business, Stamp
from sava_loyalty.repository import CodeAlreadyUsedError, InMemoryRepository
from sava_loyalty.services import LoyaltyService, Reason
from tests.conftest import PEPPER, STAFF_PIN, START, FrozenClock
from tests.test_github_store import FakeClient
from tests.test_repository import any_repo  # noqa: F401 - shared fixture
from tests.test_services import PHONE, join


def _setup(repo) -> tuple[LoyaltyService, FrozenClock]:
    clock = FrozenClock()
    svc = LoyaltyService(repo, clock, staff_pin=STAFF_PIN, code_pepper=PEPPER)
    business = Business(id="b1", name="SAVA SOFTWARE")
    svc.save_business(business)
    svc.create_rule(
        business,
        rule_type="visit",
        stamps_required=5,
        reward_description="Corte gratis",
        min_hours_between_stamps=0,
        stamp_expiry_days=120,
    )
    return svc, clock


def _code(i: int = 1, *, minutes_ago: float = 0, used: bool = False):
    created = START - timedelta(minutes=minutes_ago)
    code = build_auth_code(f"{i:06d}", PEPPER, created, 10, "")
    if used:
        code = dataclasses.replace(code, used_at=created, used_by_customer_id="c1")
    return code


# ------------------------------------------------------------------ pure rule
def test_stale_codes_are_unused_and_past_the_grace_period() -> None:
    fresh = _code(1, minutes_ago=5)
    expired_recently = _code(2, minutes_ago=60)
    old_unused = _code(3, minutes_ago=10 + STALE_CODE_GRACE.total_seconds() / 60 + 1)
    old_used = _code(4, minutes_ago=60 * 24 * 30, used=True)
    stale = stale_code_ids([fresh, expired_recently, old_unused, old_used], START)
    assert stale == {old_unused.id}


# ------------------------------------------------------------------ one commit on GitHub
def test_stamp_is_a_single_github_commit() -> None:
    client = FakeClient()
    svc, _ = _setup(GitHubRepository(client, read_cache_seconds=0))
    join(svc)
    code, _ = svc.generate_auth_code("Caja")
    before = client.puts
    result = svc.register_stamp(PHONE, code)
    assert result.ok and result.progress.valid_stamps == 1
    assert client.puts - before == 1  # code marked used + stamp added together


def test_new_code_and_cleanup_share_one_github_commit() -> None:
    client = FakeClient()
    repo = GitHubRepository(client, read_cache_seconds=0)
    svc, clock = _setup(repo)
    svc.generate_auth_code()
    clock.advance(days=2)
    before = client.puts
    _, fresh = svc.generate_auth_code()
    assert client.puts - before == 1
    assert [c.id for c in repo.list_auth_codes()] == [fresh.id]


# ------------------------------------------------------------------ every backend
def test_generate_code_prunes_only_stale_unused_codes(any_repo) -> None:  # noqa: F811
    svc, clock = _setup(any_repo)
    join(svc)
    used_plain, used = svc.generate_auth_code()
    assert svc.register_stamp(PHONE, used_plain).ok
    _, abandoned = svc.generate_auth_code()
    clock.advance(hours=23)
    _, recent = svc.generate_auth_code()  # abandoned is expired but still inside the grace
    assert {c.id for c in any_repo.list_auth_codes()} == {used.id, abandoned.id, recent.id}
    clock.advance(days=2)
    _, newest = svc.generate_auth_code()
    assert {c.id for c in any_repo.list_auth_codes()} == {used.id, newest.id}
    assert len(any_repo.list_stamps()) == 1  # the used code's stamp keeps its reference


def test_record_stamp_writes_code_and_stamp(any_repo) -> None:  # noqa: F811
    code = _code()
    any_repo.add_auth_code(code)
    used = dataclasses.replace(code, used_at=START, used_by_customer_id="c1")
    stamp = Stamp(id="s1", customer_id="c1", rule_id="r1", created_at=START, auth_code_id=code.id)
    any_repo.record_stamp(used, stamp)
    assert any_repo.get_auth_code_by_hash(code.code_hash) == used
    assert any_repo.list_stamps() == [stamp]


# ------------------------------------------------------------------ races between devices
@pytest.mark.parametrize("make_repo", [InMemoryRepository, lambda: GitHubRepository(FakeClient())])
def test_code_used_by_another_device_is_refused_and_nothing_is_written(make_repo) -> None:
    repo = make_repo()
    code = _code()
    repo.add_auth_code(code)
    first = dataclasses.replace(code, used_at=START, used_by_customer_id="c1")
    stamp = Stamp(id="s1", customer_id="c1", rule_id="r1", created_at=START, auth_code_id=code.id)
    repo.record_stamp(first, stamp)
    second = dataclasses.replace(code, used_at=START, used_by_customer_id="c2")
    other = dataclasses.replace(stamp, id="s2", customer_id="c2")
    with pytest.raises(CodeAlreadyUsedError):
        repo.record_stamp(second, other)
    assert repo.list_stamps() == [stamp]
    assert repo.get_auth_code_by_hash(code.code_hash) == first


def test_service_reports_code_used_when_another_device_won_the_race(monkeypatch) -> None:
    repo = InMemoryRepository()
    svc, _ = _setup(repo)
    join(svc)
    join(svc, phone="300 765 4321", name="Beto")
    plain, auth = svc.generate_auth_code()
    assert svc.register_stamp("300 765 4321", plain).ok
    # this device read the code before the other one saved it
    monkeypatch.setattr(repo, "get_auth_code_by_hash", lambda _h: auth)
    result = svc.register_stamp(PHONE, plain)
    assert not result.ok and result.reason is Reason.CODIGO_USADO
    assert len(repo.list_stamps()) == 1
