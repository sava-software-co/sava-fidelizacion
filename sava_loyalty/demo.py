"""Demo data: a barbershop and a perfume shop with clearly fake customers."""

from __future__ import annotations

from datetime import datetime, timedelta

from .models import Business, Customer, Stamp, new_id
from .repository import Repository
from .services import LoyaltyService

DEMO_KINDS = ("barberia", "perfumeria")


def seed_demo(repo: Repository, service: LoyaltyService, kind: str, now: datetime) -> int:
    """Create the demo business, its rule and fake customers/stamps. Returns customers created."""
    if kind not in DEMO_KINDS:
        raise ValueError(f"kind must be one of {DEMO_KINDS}")
    if repo.list_customers():
        raise ValueError("Ya hay clientes: los datos demo solo se cargan en un sistema vacío.")
    if kind == "barberia":
        business = Business(id="demo-barberia", name="Barbería Demo", primary_color="#2563EB")
        rule_fields = {
            "rule_type": "visit",
            "stamps_required": 5,
            "reward_description": "Corte gratis",
            "min_hours_between_stamps": 20,
            "stamp_expiry_days": 120,
        }
        amounts: list[int | None] = [None] * 6
    else:
        business = Business(id="demo-perfumeria", name="Perfumería Demo", primary_color="#8B5CF6")
        rule_fields = {
            "rule_type": "purchase",
            "stamps_required": 5,
            "reward_description": "Perfume de 30 ml de regalo",
            "min_purchase_cop": 50_000,
            "min_hours_between_stamps": 20,
            "stamp_expiry_days": 120,
        }
        amounts = [50_000, 85_000, 120_000, 50_000, 64_000, 99_000]
    repo.save_business(business)
    rule = service.create_rule(business, **rule_fields)
    stamp_counts = [5, 3, 2, 1, 4, 0]
    for i, count in enumerate(stamp_counts, start=1):
        customer = Customer(
            id=new_id("cus"),
            name=f"Cliente Demo {i}",
            phone_e164=f"+57300000000{i}",
            created_at=now - timedelta(days=100),
            data_consent=True,
            consent_at=now - timedelta(days=100),
        )
        repo.add_customer(customer)
        for j in range(count):
            repo.add_stamp(
                Stamp(
                    id=new_id("stp"),
                    customer_id=customer.id,
                    rule_id=rule.id,
                    created_at=now - timedelta(days=(count - 1 - j) * 14 + i * 2),
                    auth_code_id="seed",
                    amount_cop=amounts[i - 1],
                    staff_label="demo",
                )
            )
    return len(stamp_counts)
