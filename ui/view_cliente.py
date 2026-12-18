"""Cliente view: the customer looks up their card and types the staff's code."""

from __future__ import annotations

import streamlit as st

from sava_loyalty.sanitize import is_http_url
from ui.bootstrap import two_pane
from ui.components import phone_lookup, program_panel


def render(ctx, business) -> None:
    main, side = two_pane()
    with main:
        if business.payment_url and is_http_url(business.payment_url):
            st.link_button("💳 Pagar", business.payment_url, type="primary", width="stretch")
        phone_lookup(ctx, business, key="inicio")
    with side:
        program_panel(ctx, business)
