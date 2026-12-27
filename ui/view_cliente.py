"""Cliente view, compact for a ~390 px phone: one row of icon buttons, the card with its prizes
right under it, «Cómo sumo» as a three-step strip and only the 2-3 questions people ask most.

Every text comes from ``sava_loyalty.guide`` (pure, tested); this module only lays it out. The
icon buttons are plain links: in-page anchors (``#mi-tarjeta``...) or the business's own payment
and WhatsApp links, so there is no custom JavaScript and nothing about the customer goes in a URL.
"""

from __future__ import annotations

import streamlit as st

from sava_loyalty import guide
from sava_loyalty import html_blocks as blocks
from ui.bootstrap import desk_only, section, two_pane
from ui.components import phone_lookup, program_panel


def render(ctx, business) -> None:
    rule = ctx.service.get_active_rule()
    main, side = two_pane()
    with main:
        tiles = guide.portal_tiles(business)
        st.markdown(
            blocks.quick_actions_html(
                [(t.key, t.title, t.detail, t.url) for t in tiles], compact=True
            ),
            unsafe_allow_html=True,
        )
        _anchor(guide.CARD_ANCHOR)
        progress = phone_lookup(ctx, business, key="inicio")
        _anchor(guide.PRIZES_ANCHOR)
        _prizes(rule, progress)
    with side:
        _anchor(guide.STEPS_ANCHOR)
        section("Cómo sumo")
        steps = [(s.title, s.detail) for s in guide.earn_steps(rule)]
        st.markdown(blocks.flow_html(steps, guide.steps_done(progress)), unsafe_allow_html=True)
        _anchor(guide.FAQ_ANCHOR)
        section("Preguntas")
        for question, answer in guide.faq(rule, business):
            with st.expander(question):
                st.markdown(blocks.answer_html(answer), unsafe_allow_html=True)
        with desk_only("programa"):  # phones already have all of this above: keep them short
            program_panel(ctx, business)


def _prizes(rule, progress) -> None:
    """The prizes as compact lines under the card (with the card open: how close each one is)."""
    prizes = guide.prizes(rule, progress)
    if not prizes:
        return
    section("Tus premios")
    st.markdown(
        blocks.prizes_html([(p.title, p.cost, p.status, p.percent, p.ready) for p in prizes]),
        unsafe_allow_html=True,
    )


def _anchor(name: str) -> None:
    st.markdown(blocks.anchor_html(name), unsafe_allow_html=True)
