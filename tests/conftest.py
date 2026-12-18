from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from sava_loyalty.models import Business
from sava_loyalty.repository import InMemoryRepository
from sava_loyalty.services import LoyaltyService

START = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)  # 10:00 in Bogota
STAFF_PIN = "1234"
PEPPER = "test-pepper"


class FrozenClock:
    """Callable clock that tests can move forward."""

    def __init__(self, now: datetime = START) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock()


@pytest.fixture
def repo() -> InMemoryRepository:
    return InMemoryRepository()


@pytest.fixture
def service(repo: InMemoryRepository, clock: FrozenClock) -> LoyaltyService:
    return LoyaltyService(repo, clock, staff_pin=STAFF_PIN, code_pepper=PEPPER)


@pytest.fixture
def barber(service: LoyaltyService) -> LoyaltyService:
    """Service configured as a barbershop: 5 visits, 20 h between stamps, 120-day expiry."""
    business = Business(id="b1", name="Barbería Test")
    service.save_business(business)
    service.create_rule(
        business,
        rule_type="visit",
        stamps_required=5,
        reward_description="Corte gratis",
        min_hours_between_stamps=20,
        stamp_expiry_days=120,
    )
    return service


@pytest.fixture
def perfume(service: LoyaltyService) -> LoyaltyService:
    business = Business(id="b2", name="Perfumería Test")
    service.save_business(business)
    service.create_rule(
        business,
        rule_type="purchase",
        stamps_required=5,
        reward_description="Perfume gratis",
        min_purchase_cop=50_000,
        min_hours_between_stamps=20,
        stamp_expiry_days=120,
    )
    return service
