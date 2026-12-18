"""Fingerprint of the domain-layer source code.

Streamlit reloads edited modules after a redeploy, but objects kept in ``st.cache_resource``
were built from the old modules. Their exceptions then belong to stale classes and
``except CustomerNotFoundError`` no longer matches. Keying the cache on this fingerprint
rebuilds the service whenever the code changes.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def source_fingerprint(directory: Path = PACKAGE_DIR) -> str:
    """Short SHA-256 over the names and bytes of every ``*.py`` file in ``directory``."""
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()[:16]
