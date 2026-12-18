"""Landing opened by a SAVA NFC tag: branding, "Ver mis sellos" and optional payment link."""

from __future__ import annotations

import streamlit as st

from sava_loyalty.sanitize import is_http_url
from ui.bootstrap import page_setup, render_footer
from ui.components import contact_links, phone_lookup

ctx, business = page_setup("NFC")
if not ctx.config.nfc_enabled:
    st.info("El acceso NFC no está activado para este negocio.")
    render_footer()
    st.stop()

with st.expander("🎟️ Ver mis sellos", expanded=True):
    phone_lookup(ctx, business, "nfc", allow_register=True)
if business.payment_url and is_http_url(business.payment_url):
    st.link_button("💳 Pagar", business.payment_url, type="primary", use_container_width=True)
contact_links(business)
render_footer()
