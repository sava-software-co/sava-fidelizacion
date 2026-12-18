"""Customer page: type your phone, see your stamp card, or create one in seconds."""

from __future__ import annotations

from ui.bootstrap import page_setup, render_footer
from ui.components import contact_links, phone_lookup

ctx, business = page_setup("Mis sellos")
phone_lookup(ctx, business, "cliente")
contact_links(business)
render_footer()
