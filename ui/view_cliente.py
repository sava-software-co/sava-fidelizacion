"""Cliente view: shortcuts, the customer's card (phone lookup + code) and a tap-through guide."""

from __future__ import annotations

import streamlit as st

from sava_loyalty import guide
from sava_loyalty import html_blocks as blocks
from ui.bootstrap import two_pane
from ui.components import phone_lookup, program_panel


def render(ctx, business) -> None:
    main, side = two_pane()
    with main:
        actions = guide.quick_actions(business)
        if actions:
            st.markdown(
                blocks.quick_actions_html([(a.key, a.title, a.detail, a.url) for a in actions]),
                unsafe_allow_html=True,
            )
        phone_lookup(ctx, business, key="inicio")
        _how_it_works(ctx, business)
    with side:
        program_panel(ctx, business)


def _how_it_works(ctx, business) -> None:
    """Three topics the customer taps through; one short answer each, no scrolling walls of text."""
    answers = guide.how_it_works(ctx.service.get_active_rule(), business.name)
    st.markdown('<div class="sava-section">¿Cómo funciona?</div>', unsafe_allow_html=True)
    topic = st.segmented_control(
        "¿Cómo funciona?",
        list(guide.TOPICS),
        default=guide.TOPICS[0],
        key="guide_topic",
        label_visibility="collapsed",
        width="stretch",
    )
    st.markdown(blocks.bullets_html(answers[topic or guide.TOPICS[0]]), unsafe_allow_html=True)
