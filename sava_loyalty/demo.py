"""Demo data: a barbershop, a perfume shop and a phone shop with clearly fake customers."""

from __future__ import annotations

from datetime import datetime, timedelta

from .models import Business, Customer, Stamp, new_id
from .points import points_for
from .repository import Repository
from .services import LoyaltyService

DEMO_KINDS = ("barberia", "perfumeria", "celulares", "puntos")

# Spanish label of each demo, for pickers in the UI.
DEMO_LABELS = {
    "barberia": "Barbería",
    "perfumeria": "Perfumería",
    "celulares": "Celulares y tecnología",
    "puntos": "Puntos por compra con premios por escalas",
}

# Ready-made demo businesses for sales visits: (business name, link slug). The link is
# ``?n=<slug>``. The name and look are changed later in Admin once the client sends its logo.
DEMO_PRESETS = {
    "perfumeria": ("Perfumes Demo", "perfumes-demo"),
    "celulares": ("Celulares Demo", "celulares-demo"),
    "puntos": ("SAVA Puntos Demo", "sava-puntos"),
}

_DEMOS: dict[str, dict[str, object]] = {
    "barberia": {
        "id": "demo-barberia",
        "name": "Barbería Demo",
        "color": "#1D4ED8",
        "rule": {
            "rule_type": "visit",
            "stamps_required": 5,
            "reward_description": "Corte gratis",
            "min_hours_between_stamps": 20,
            "stamp_expiry_days": 120,
        },
        "amounts": [None] * 6,
    },
    "perfumeria": {
        "id": "demo-perfumeria",
        "name": "Perfumería Demo",
        "color": "#8B5CF6",
        "rule": {
            "rule_type": "purchase",
            "stamps_required": 5,
            "reward_description": "Perfume de 30 ml de regalo",
            "min_purchase_cop": 50_000,
            "min_hours_between_stamps": 20,
            "stamp_expiry_days": 120,
        },
        "amounts": [50_000, 85_000, 120_000, 50_000, 64_000, 99_000],
    },
    "celulares": {
        "id": "demo-celulares",
        "name": "Celulares Demo",
        "color": "#0891B2",
        "rule": {
            "rule_type": "purchase",
            "stamps_required": 5,
            "reward_description": "Vidrio templado e instalación gratis",
            "min_purchase_cop": 30_000,
            "min_hours_between_stamps": 20,
            "stamp_expiry_days": 180,
        },
        "amounts": [35_000, 60_000, 120_000, 45_000, 80_000, 150_000],
    },
    "puntos": {
        "id": "demo-puntos",
        "name": "SAVA Puntos Demo",
        "color": "#1D4ED8",
        "rule": {
            "rule_type": "points",
            "stamps_required": 1,
            "reward_description": "Café gratis",
            "cop_per_point": 1000,
            "tiers": "50|Café gratis;120|Almuerzo gratis;300|Bono de $30.000",
            "min_hours_between_stamps": 0,
            "stamp_expiry_days": 180,
        },
        # 5 x 30.000 = 150 pts (2 premios), 75, 40, 15, 48 (casi el primero) y 0 puntos.
        "amounts": [30_000, 25_000, 20_000, 15_000, 12_000, 10_000],
        # Joseph (26-dic): the SAVA demo uses the company's own number, so the first demo customer
        # (150 points) is looked up with SAVA's WhatsApp instead of a made-up number.
        "first_phone": "+573222074527",
    },
}


def seed_demo(
    repo: Repository,
    service: LoyaltyService,
    kind: str,
    now: datetime,
    *,
    business_name: str | None = None,
) -> int:
    """Create the demo business, its rule and fake customers/stamps. Returns customers created.

    ``business_name`` replaces the demo's default name (for example the name a client was given).
    """
    if kind not in DEMO_KINDS:
        raise ValueError(f"kind must be one of {DEMO_KINDS}")
    if repo.list_customers():
        raise ValueError("Ya hay clientes: los datos demo solo se cargan en un sistema vacío.")
    demo = _DEMOS[kind]
    business = Business(
        id=str(demo["id"]),
        name=(business_name or "").strip() or str(demo["name"]),
        primary_color=str(demo["color"]),
    )
    repo.save_business(business)
    rule = service.create_rule(business, **demo["rule"])  # type: ignore[arg-type]
    amounts: list[int | None] = demo["amounts"]  # type: ignore[assignment]
    stamp_counts = [5, 3, 2, 1, 4, 0]
    for i, count in enumerate(stamp_counts, start=1):
        customer = Customer(
            id=new_id("cus"),
            name=f"Cliente Demo {i}",
            phone_e164=(
                str(demo["first_phone"])
                if i == 1 and demo.get("first_phone")
                else f"+57300000000{i}"
            ),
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
                    points=(
                        points_for(amounts[i - 1], rule.cop_per_point or 0) if rule.is_points else 0
                    ),
                )
            )
    return len(stamp_counts)
