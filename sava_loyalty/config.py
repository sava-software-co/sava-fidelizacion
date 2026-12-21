"""App configuration parsed from ``st.secrets`` (passed in as a plain mapping)."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


class ConfigError(ValueError):
    """Raised with a Spanish message that tells the owner which secret is missing."""


@dataclass(frozen=True)
class AppConfig:
    staff_pin: str
    admin_pin: str
    code_pepper: str
    storage_backend: str = "excel"
    excel_path: str = "data/loyalty.xlsx"
    sheet_id: str = ""
    gcp_service_account: dict[str, Any] = field(default_factory=dict)
    nfc_enabled: bool = False
    session_hours: float = 8.0
    github_token: str = ""
    github_repo: str = ""
    github_path: str = "data/loyalty.xlsx"
    github_branch: str = "main"
    master_pin: str = ""  # SAVA's own PIN for the "Negocios" page; defaults to admin_pin
    # Opt-in: businesses created with "Negocios" keep their data in monthly files (negocios/<slug>/) instead of
    # one workbook. The main business is never split. See docs/ARQUITECTURA_MULTINEGOCIO.md.
    github_partitioned: bool = False

    @property
    def data_dir(self) -> str:
        """Folder of the main data file; other businesses' files live in ``<data_dir>/negocios``."""
        path = self.github_path if self.storage_backend == "github" else self.excel_path
        parent = path.rsplit("/", 1)[0] if "/" in path else ""
        return parent

    @classmethod
    def from_mapping(cls, secrets: Mapping[str, Any]) -> AppConfig:
        def req(key: str) -> str:
            value = str(secrets.get(key, "") or "").strip()
            if not value:
                raise ConfigError(f"Falta '{key}' en .streamlit/secrets.toml.")
            return value

        backend = str(secrets.get("storage_backend", "excel")).strip().lower()
        if backend not in {"excel", "gsheets", "github"}:
            raise ConfigError("storage_backend debe ser 'excel', 'gsheets' o 'github'.")
        sheet_id = str(secrets.get("sheet_id", "") or "").strip()
        service_account = dict(secrets.get("gcp_service_account", {}) or {})
        raw_json = str(secrets.get("gcp_service_account_json", "") or "").strip()
        if raw_json and not service_account:
            try:
                service_account = dict(json.loads(raw_json))
            except (json.JSONDecodeError, TypeError) as exc:
                raise ConfigError("gcp_service_account_json no es un JSON válido.") from exc
        if backend == "gsheets" and (not sheet_id or not service_account):
            raise ConfigError(
                "Con 'gsheets' se requieren 'sheet_id' y la llave de la cuenta de servicio "
                "(gcp_service_account_json)."
            )
        github_repo = str(secrets.get("github_repo", "") or "").strip()
        github_token = str(secrets.get("github_token", "") or "").strip()
        if backend == "github":
            github_repo, github_token = req("github_repo"), req("github_token")
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", github_repo):
                raise ConfigError("github_repo debe tener el formato 'dueño/repositorio'.")
        staff_pin, admin_pin = req("staff_pin"), req("admin_pin")
        if staff_pin == admin_pin:
            raise ConfigError("staff_pin y admin_pin deben ser distintos.")
        master_pin = str(secrets.get("sava_master_pin", "") or "").strip() or admin_pin
        if master_pin == staff_pin:
            raise ConfigError("sava_master_pin no puede ser igual a staff_pin.")
        return cls(
            staff_pin=staff_pin,
            admin_pin=admin_pin,
            code_pepper=req("code_pepper"),
            storage_backend=backend,
            excel_path=str(secrets.get("excel_path", "data/loyalty.xlsx")),
            sheet_id=sheet_id,
            gcp_service_account=service_account,
            nfc_enabled=bool(secrets.get("nfc_enabled", False)),
            session_hours=float(secrets.get("session_hours", 8)),
            github_token=github_token,
            github_repo=github_repo,
            github_path=str(secrets.get("github_path", "data/loyalty.xlsx")),
            github_branch=str(secrets.get("github_branch", "main")),
            master_pin=master_pin,
            github_partitioned=bool(secrets.get("github_partitioned", False)),
        )
