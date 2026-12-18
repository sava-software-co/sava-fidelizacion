"""Old customer address (/Cliente): printed QR codes still point here, so send them home."""

from __future__ import annotations

import streamlit as st

from sava_loyalty.tenants import is_valid_slug

# Keep the business of the link (?n=<slug>) so an old QR never lands on another business.
slug = str(st.query_params.get("n", "")).strip().lower()
st.switch_page("app.py", query_params={"n": slug} if is_valid_slug(slug) else None)
