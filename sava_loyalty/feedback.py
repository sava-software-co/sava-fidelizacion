"""Words of the small «Cambio guardado» notices (pure, no Streamlit).

The UI shows one short notice after every save that worked, and a clear one when a save failed.
A failed save never looks saved: the message always says that nothing was stored.
"""

from __future__ import annotations

from dataclasses import dataclass

from .github_store import ConflictError, GitHubError
from .tenants import StoreConflictError

SAVED = "Cambio guardado"
SAVED_ICON = "✅"
ERROR_ICON = "⚠️"

# What the notice says for each kind of save (all plain words, nothing from the customer).
MESSAGES = {
    "stamp": "Sello guardado",
    "points": "Puntos guardados",
    "redeem": "Premio entregado y guardado",
    "customer": "Cliente guardado",
    "delete": "Cliente borrado",
    "business": "Datos del negocio guardados",
    "rule": "Regla guardada",
    "security": "Seguridad guardada",
    "code": "Código listo",
    "tenant": "Negocio guardado",
}

CONFLICT = (
    "Otra persona guardó al mismo tiempo y tu cambio NO se guardó. Vuelve a intentarlo: "
    "ya tienes los datos más recientes."
)
OFFLINE = (
    "No se pudo guardar: la conexión con la base de datos falló. Tu cambio NO se guardó. "
    "Revisa el internet y vuelve a intentarlo."
)


@dataclass(frozen=True)
class Notice:
    text: str
    icon: str
    ok: bool


def saved(kind: str = "") -> Notice:
    """Notice for a save that worked (``kind`` picks the words; unknown kinds say «Cambio guardado»)."""
    return Notice(MESSAGES.get(kind, SAVED), SAVED_ICON, True)


def is_save_error(exc: BaseException) -> bool:
    """Errors of the data store that the screen explains (anything else is a bug and propagates)."""
    return isinstance(exc, (GitHubError, StoreConflictError, OSError))


def save_error(exc: BaseException) -> Notice:
    """Notice for a save that failed. Store messages are already plain Spanish and never hold the
    token; anything else gets a generic message (no paths or traces on screen)."""
    if isinstance(exc, (ConflictError, StoreConflictError)):
        text = CONFLICT
    elif isinstance(exc, GitHubError):
        detail = str(exc).strip()
        text = f"{detail} Tu cambio NO se guardó." if detail else OFFLINE
    else:
        text = OFFLINE
    return Notice(text, ERROR_ICON, False)
