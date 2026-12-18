"""Landing page of the loyalty app: one big action for customers, discreet access for staff."""

from __future__ import annotations

import streamlit as st

from sava_loyalty.html_blocks import steps_html
from ui.bootstrap import page_setup, render_footer
from ui.components import CUSTOMER_STEPS

ctx, business = page_setup("Inicio", require_business=True)

# Desktop: action on the left, "how it works" on the right. Phones: the action comes first.
action, info = st.columns([1, 1], gap="large")
with action:
    st.markdown(
        '<div class="sava-panel"><div class="sava-h">Tu tarjeta de sellos</div>'
        "Consulta tus sellos con tu número de celular. Sin apps ni contraseñas.</div>",
        unsafe_allow_html=True,
    )
    with st.container(key="cta"):
        if st.button("Ver mis sellos", type="primary", width="stretch"):
            st.switch_page("pages/1_Cliente.py")
    if ctx.config.nfc_enabled:
        st.page_link("pages/4_NFC.py", label="Acceso NFC", icon="📲")
    with st.expander("Acceso del negocio"):
        st.page_link("pages/2_Mostrador.py", label="Mostrador (personal)", icon="🧾")
        st.page_link("pages/3_Admin.py", label="Administración", icon="⚙️")
with info:
    st.markdown(
        '<div class="sava-panel"><div class="sava-h">Cómo funciona</div>'
        f"{steps_html(CUSTOMER_STEPS)}"
        '<p class="sava-note">Cada visita o compra suma un sello. Al completar la tarjeta, '
        "reclamas tu premio en el mostrador.</p>"
        '<p class="sava-note">Tus datos se tratan conforme a la Ley 1581 de 2012.</p></div>',
        unsafe_allow_html=True,
    )
render_footer()
