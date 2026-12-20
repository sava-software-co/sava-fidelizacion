"""Seed demo data into an Excel file (developer convenience).

The same operation is available from the web app: Negocios -> Nuevo negocio -> "Datos de ejemplo".

Usage: python scripts/seed_demo.py --kind barberia|perfumeria|celulares [--path data/demo.xlsx]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sava_loyalty.clock import system_clock  # noqa: E402
from sava_loyalty.demo import DEMO_KINDS, seed_demo  # noqa: E402
from sava_loyalty.repository import ExcelRepository  # noqa: E402
from sava_loyalty.services import LoyaltyService  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=DEMO_KINDS, default="barberia")
    parser.add_argument("--path", default="data/demo.xlsx")
    args = parser.parse_args()
    repo = ExcelRepository(args.path)
    service = LoyaltyService(repo, system_clock, staff_pin="demo-not-used", code_pepper="demo")
    created = seed_demo(repo, service, args.kind, system_clock())
    print(f"Demo '{args.kind}' cargado en {args.path}: {created} clientes de ejemplo.")


if __name__ == "__main__":
    main()
