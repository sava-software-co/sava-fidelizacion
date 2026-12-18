"""Customer page: type your phone, see your stamp card, or create one in seconds."""

from __future__ import annotations

from ui.bootstrap import page_setup, render_footer, two_pane
from ui.components import phone_lookup, program_panel

ctx, business = page_setup("Mis sellos")
main, side = two_pane((3, 2))
with main:
    phone_lookup(ctx, business, "cliente")
with side:
    program_panel(ctx, business)
render_footer()
