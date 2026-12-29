""" "Save to Google Wallet" button and the iPhone home-screen tip under the customer's card.

The button only shows in SAVA's own program (never in a client business) when the owner has set up the ``[google_wallet]`` section of the Streamlit
secrets (issuer account, service account and a public logo). Without it nothing is shown, so the
app keeps working exactly as before.
"""

from __future__ import annotations

import time

import streamlit as st

from sava_loyalty import wallet
from sava_loyalty.models import Business
from sava_loyalty.qr import business_link
from sava_loyalty.services import Progress
from ui.bootstrap import Context

IPHONE_TIP = (
    "En iPhone: abre este enlace en Safari, toca Compartir y luego «Agregar a pantalla de inicio». "
    "Tu tarjeta queda como un ícono en tu celular."
)


def wallet_section() -> dict:
    """The ``[google_wallet]`` secrets section (empty when it is missing). Never displayed."""
    try:
        return dict(st.secrets.get(wallet.SECRETS_SECTION, {}))
    except Exception:  # noqa: BLE001 - no secrets file at all: the feature stays hidden
        return {}


def wallet_offered(ctx: Context) -> bool:
    """Google Wallet is shown only in SAVA's own program, never to a client business."""
    return ctx.tenant.is_default


def render_wallet_options(ctx: Context, business: Business, progress: Progress) -> None:
    section = wallet_section() if wallet_offered(ctx) else {}
    slug = "" if ctx.tenant.is_default else ctx.tenant.slug
    try:
        config = wallet.WalletConfig.from_mapping(section)
    except ValueError:  # malformed secrets: Administración explains it; customers see no button
        config = None
    base = str(section.get("card_base_url") or "")
    logo = wallet.pass_logo_url(section, slug or "principal")
    if config is not None and logo and base.startswith("https://"):
        try:
            card_url = business_link(base, slug)
            klass = wallet.build_loyalty_class(config, business, logo)
            obj = wallet.build_loyalty_object(config, business, progress, card_url)
            url = wallet.save_url(config, klass, obj, int(time.time()))
        except ValueError:
            url = ""
        if url:
            st.link_button("Guardar en Google Wallet", url, width="stretch")
            st.caption(
                "Para Android con Google Wallet. Tu tarjeta queda en la cartera del celular."
            )
    with st.expander("¿Tienes iPhone?"):
        st.markdown(IPHONE_TIP)
