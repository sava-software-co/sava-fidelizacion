"""Customer page: see stamp card, register a new card."""

from __future__ import annotations

import streamlit as st

from ui.bootstrap import page_setup, render_footer
from ui.components import contact_links, phone_lookup

ctx, business = page_setup("Mis sellos")
st.write("Escribe tu celular para ver tu tarjeta.")
phone_lookup(ctx, business, "cliente")
contact_links(business)
render_footer()
