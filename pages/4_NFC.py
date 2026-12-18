"""Landing opened by a SAVA NFC tag: pay (optional) and see your stamps in one tap."""

from __future__ import annotations

import streamlit as st

from sava_loyalty.sanitize import is_http_url
from ui.bootstrap import page_setup, render_footer
from ui.components import contact_links, phone_lookup

ctx, business = page_setup("NFC", eyebrow="Acceso rápido")
if not ctx.config.nfc_enabled:
    st.info("El acceso NFC no está activado para este negocio.")
    render_footer()
    st.stop()

if business.payment_url and is_http_url(business.payment_url):
    st.container(key="narrow_pay").link_button(
        "💳 Pagar", business.payment_url, type="primary", width="stretch"
    )
phone_lookup(ctx, business, "nfc", allow_register=True)
contact_links(business)
render_footer()
