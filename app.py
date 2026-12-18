"""Landing page of the loyalty app: one big action for customers, discreet access for staff."""

from __future__ import annotations

import streamlit as st

from ui.bootstrap import page_setup, render_footer, two_pane
from ui.components import phone_lookup, program_panel

ctx, business = page_setup("Inicio", require_business=True)

main, side = two_pane((3, 2))
with main:
    phone_lookup(ctx, business, key="inicio")
    if ctx.config.nfc_enabled:
        st.page_link("pages/4_NFC.py", label="Acceso NFC", icon="📲")
with side:
    program_panel(ctx, business)
    with st.expander("Acceso del negocio"):
        st.page_link("pages/2_Mostrador.py", label="Mostrador (personal)", icon="🧾")
        st.page_link("pages/3_Admin.py", label="Administración", icon="⚙️")
render_footer()
