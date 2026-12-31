"""0.19: reads never wait, saves are one confirmed commit, short outages do not close the page."""

from __future__ import annotations

import threading
import time

import pytest

from sava_loyalty.github_store import ConflictError, GitHubRepository, TransientGitHubError
from sava_loyalty.models import Business, Redemption
from sava_loyalty.repository import (
    CustomerExistsError,
    InMemoryRepository,
    RewardAlreadyDeliveredError,
)
from sava_loyalty.services import LoyaltyService, Reason
from tests.conftest import PEPPER, STAFF_PIN, START, FrozenClock
from tests.test_github_store import FakeClient, customer

PHONE = "3001112233"
RULE = {"rule_type": "visit", "stamps_required": 2, "reward_description": "Corte gratis"}


class CountingClient(FakeClient):
    def __init__(self) -> None:
        super().__init__()
        self.gets = 0
        self.down = False

    def get_file(self):
        self.gets += 1
        if self.down:
            raise TransientGitHubError("No se pudo conectar con GitHub.")
        return super().get_file()


def _service(repo) -> LoyaltyService:
    return LoyaltyService(repo, FrozenClock(), staff_pin=STAFF_PIN, code_pepper=PEPPER)


def test_a_save_on_known_data_does_not_download_it_again() -> None:
    client = CountingClient()
    repo = GitHubRepository(client, read_cache_seconds=60)
    repo.add_customer(customer(1))
    gets = client.gets
    repo.add_customer(customer(2))
    assert client.gets == gets and len(repo.list_customers()) == 2


def test_a_save_over_someone_elses_change_keeps_both() -> None:
    client = CountingClient()
    a = GitHubRepository(client, read_cache_seconds=3600)
    b = GitHubRepository(client, read_cache_seconds=3600)
    assert a.list_customers() == b.list_customers() == []
    a.add_customer(customer(1))
    b.add_customer(customer(2))  # b still remembers the empty file: conflict, then fresh data
    assert {c.id for c in b.list_customers()} == {"c1", "c2"}


def test_reads_do_not_wait_for_a_save_and_never_show_it_early() -> None:
    client = CountingClient()
    repo = GitHubRepository(client, read_cache_seconds=60)
    repo.list_customers()
    started, release = threading.Event(), threading.Event()
    real = client.put_file

    def slow(*args):
        started.set()
        release.wait(5)
        return real(*args)

    client.put_file = slow
    saving = threading.Thread(target=repo.add_customer, args=(customer(1),))
    saving.start()
    assert started.wait(5)
    seen: list = []
    reader = threading.Thread(target=lambda: seen.append(repo.list_customers()))
    reader.start()
    reader.join(2)
    release.set()
    saving.join(5)
    assert seen == [[]]  # answered during the save, without the unconfirmed customer
    assert len(repo.list_customers()) == 1


def test_an_old_read_is_refreshed_in_the_background(monkeypatch) -> None:
    client = CountingClient()
    repo = GitHubRepository(client, read_cache_seconds=0.5)
    writer = GitHubRepository(client, read_cache_seconds=0)
    assert repo.list_customers() == []
    writer.add_customer(customer(1))
    time.sleep(0.55)
    assert repo.list_customers() == []  # answers at once with what it has...
    deadline = time.monotonic() + 3
    while not repo.list_customers() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert len(repo.list_customers()) == 1  # ...and catches up by itself


def test_a_short_outage_shows_the_last_good_read_but_never_saves() -> None:
    client = CountingClient()
    repo = GitHubRepository(client, read_cache_seconds=60)
    repo.add_customer(customer(1))
    client.down = True
    repo.invalidate()
    assert len(repo.list_customers()) == 1
    with pytest.raises(TransientGitHubError):
        repo.add_customer(customer(2))
    client.down = False
    assert [c.id for c in repo.list_customers()] == ["c1"]


def test_an_unknown_save_result_is_checked_before_saving_again() -> None:
    client = CountingClient()
    repo = GitHubRepository(client, read_cache_seconds=60)
    repo.list_customers()
    real = client.put_file

    def landed_but_unknown(*args):
        real(*args)
        raise TransientGitHubError("No se pudo conectar con GitHub.")

    client.put_file = landed_but_unknown
    with pytest.raises(TransientGitHubError):
        repo.add_customer(customer(1))
    client.put_file = real
    repo.add_customer(customer(2))
    assert {c.id for c in repo.list_customers()} == {"c1", "c2"}


def test_a_new_rule_and_its_activation_are_one_commit() -> None:
    client = CountingClient()
    svc = _service(GitHubRepository(client, read_cache_seconds=60))
    business = Business(id="b", name="Uno")
    svc.save_business(business)
    puts = client.puts
    rule = svc.create_rule(business, **RULE)
    assert client.puts == puts + 1 and svc.get_active_rule() == rule
    assert svc.edit_rule(**RULE).version == 1  # nothing changed: no new version, no save
    assert client.puts == puts + 1


def test_a_public_repository_is_never_remembered_as_private() -> None:
    client = CountingClient()
    repo = GitHubRepository(client)
    client.private = False
    assert repo.is_private() is False
    client.private = True
    assert repo.is_private() is True


def test_a_phone_is_registered_only_once_even_with_two_writers() -> None:
    repo = InMemoryRepository()
    repo.add_customer(customer(1))
    with pytest.raises(CustomerExistsError):
        repo.add_customer(customer(1))
    svc = _service(repo)
    repo.get_customer_by_phone = lambda _phone: None  # what a stale reader would see
    assert svc.register_customer("Ana", "3000000001", True).reason is Reason.YA_REGISTRADO
    assert len(repo.list_customers()) == 1


def test_a_stamp_is_never_spent_twice() -> None:
    repo = InMemoryRepository()
    first = Redemption("r1", "c1", "rule", START, 2, "s1;s2", "")
    repo.add_redemption(first)
    with pytest.raises(RewardAlreadyDeliveredError):
        repo.add_redemption(Redemption("r2", "c1", "rule", START, 2, "s2;s3", ""))
    assert repo.list_redemptions() == [first]


def test_a_double_tap_is_saved_once_and_a_failure_can_be_retried(barber) -> None:
    assert not barber.once("t", lambda: barber.register_customer("", PHONE, True)).ok
    first = barber.once("t", lambda: barber.register_customer("Ana", PHONE, True))
    again = barber.once("t", lambda: barber.register_customer("Ana", PHONE, True))
    assert first.ok and again is first
    assert barber.register_customer("Ana", PHONE, True).reason is Reason.YA_REGISTRADO
    code = barber.once("g", barber.generate_auth_code)
    assert barber.once("g", barber.generate_auth_code) == code


def test_a_conflict_that_never_ends_is_reported() -> None:
    client = CountingClient()
    repo = GitHubRepository(client, read_cache_seconds=60)
    client.inject_conflicts = 99
    with pytest.raises(ConflictError):
        repo.add_customer(customer(1))
    client.inject_conflicts = 0
    assert repo.list_customers() == []
