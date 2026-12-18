"""Cliente view: the customer looks up their card and types the staff's code."""

from __future__ import annotations

from ui.bootstrap import safe_page_link, two_pane
from ui.components import phone_lookup, program_panel


def render(ctx, business) -> None:
    main, side = two_pane()
    with main:
        phone_lookup(ctx, business, key="inicio")
        if ctx.config.nfc_enabled:
            safe_page_link("pages/4_NFC.py", "Acceso NFC", "📲")
    with side:
        program_panel(ctx, business)
