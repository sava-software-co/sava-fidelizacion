"""Landing page of the loyalty app."""

from __future__ import annotations

import streamlit as st

from ui.bootstrap import page_setup, render_footer

ctx, business = page_setup("Inicio", require_business=True)

st.write("Acumula sellos en cada visita y gana tu premio.")
st.page_link("pages/1_Cliente.py", label="Ver mis sellos", icon="🎟️")
st.page_link("pages/2_Mostrador.py", label="Mostrador (personal)", icon="🧾")
st.page_link("pages/3_Admin.py", label="Administración", icon="⚙️")
if ctx.config.nfc_enabled:
    st.page_link("pages/4_NFC.py", label="Acceso NFC", icon="📲")
render_footer()
