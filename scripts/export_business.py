"""Export one business to a single .xlsx (all months merged): a backup, or the hand-over to the client.

    GITHUB_TOKEN=... python scripts/export_business.py --repo owner/data --path data/negocios/ana.xlsx --out ana.xlsx

``--path`` is the business's file as listed in the Negocios page; if the business is stored in monthly files
(``github_partitioned``) the folder next to it (``data/negocios/ana/``) is read instead. Read only: nothing is
written to the data repository.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sava_loyalty.partitioned_store import FileStore, HttpFileStore, PartitionedClient  # noqa: E402


def export(files: FileStore, path: str) -> bytes:
    """The whole business as one workbook: monthly files merged, or the single file as it is."""
    client = PartitionedClient(files, path.removesuffix(".xlsx"), legacy_path=path)
    got = client.get_file()
    if got is None:
        raise SystemExit(f"No hay datos en «{path}» de ese repositorio.")
    return got[0]


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--repo", required=True, help="data repository, owner/name")
    ap.add_argument("--path", required=True, help="the business's .xlsx path in the repository")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--out", required=True, help="output .xlsx file")
    a = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise SystemExit("Falta la variable de entorno GITHUB_TOKEN.")
    book = export(HttpFileStore(token, a.repo, a.branch), a.path)
    Path(a.out).write_bytes(book)
    print(f"Listo: {a.out} ({len(book) / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
