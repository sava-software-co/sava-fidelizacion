from __future__ import annotations

import pytest

from sava_loyalty.demo import DEMO_KINDS, DEMO_LABELS, DEMO_PRESETS, seed_demo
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


def test_seed_celulares(service, repo, clock) -> None:
    assert seed_demo(repo, service, "celulares", clock()) == 6
    business, rule = service.get_business(), service.get_active_rule()
    assert business.name == "Celulares Demo"
    assert (rule.rule_type, rule.stamps_required, rule.min_purchase_cop) == ("purchase", 5, 30_000)
    assert "Vidrio templado" in rule.reward_description
    assert service.get_progress("+573000000001").reward_available
    assert service.get_progress("+573000000005").valid_stamps == 4
    assert all(s.amount_cop >= rule.min_purchase_cop for s in repo.list_stamps())


def test_seed_uses_the_given_business_name(service, repo, clock) -> None:
    seed_demo(repo, service, "perfumeria", clock(), business_name="  Aroma Viva  ")
    assert service.get_business().name == "Aroma Viva"
    assert service.get_business().primary_color == "#8B5CF6"  # the look still comes from the demo


def test_presets_are_valid_links_for_known_demos() -> None:
    from sava_loyalty.tenants import RESERVED_SLUGS, is_valid_slug

    assert {n: s for n, (_, s) in DEMO_PRESETS.items()} == {
        "perfumeria": "perfumes-demo",
        "celulares": "celulares-demo",
        "puntos": "sava-puntos",
    }
    for kind, (name, slug) in DEMO_PRESETS.items():
        assert kind in DEMO_KINDS and name.endswith("Demo")
        assert is_valid_slug(slug) and slug not in RESERVED_SLUGS


def test_every_demo_kind_has_a_unique_label() -> None:
    assert set(DEMO_LABELS) == set(DEMO_KINDS)
    assert len(set(DEMO_LABELS.values())) == len(DEMO_KINDS)


def test_seed_refuses_when_not_empty_or_bad_kind(service, repo, clock) -> None:
    seed_demo(repo, service, "barberia", clock())
    with pytest.raises(ValueError):
        seed_demo(repo, service, "perfumeria", clock())
    with pytest.raises(ValueError):
        seed_demo(repo, service, "otra", clock())
