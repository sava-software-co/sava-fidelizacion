from __future__ import annotations

import pytest

from sava_loyalty.demo import seed_demo
from tests.conftest import STAFF_PIN


def test_seed_barberia(service, repo, clock) -> None:
    assert seed_demo(repo, service, "barberia", clock()) == 6
    assert service.get_business().name == "Barbería Demo"
    rule = service.get_active_rule()
    assert (rule.stamps_required, rule.min_hours_between_stamps, rule.stamp_expiry_days) == (
        5,
        20,
        120,
    )
    assert service.get_progress("+573000000001").reward_available
    assert service.redeem_reward("+573000000001", STAFF_PIN).ok
    assert all(c.name.startswith("Cliente Demo") for c in repo.list_customers())


def test_seed_perfumeria(service, repo, clock) -> None:
    seed_demo(repo, service, "perfumeria", clock())
    assert service.get_active_rule().min_purchase_cop == 50_000
    assert service.get_progress("+573000000005").valid_stamps == 4


def test_seed_refuses_when_not_empty_or_bad_kind(service, repo, clock) -> None:
    seed_demo(repo, service, "barberia", clock())
    with pytest.raises(ValueError):
        seed_demo(repo, service, "perfumeria", clock())
    with pytest.raises(ValueError):
        seed_demo(repo, service, "otra", clock())
