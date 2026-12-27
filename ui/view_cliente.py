"""Cliente view: tiles on top, the customer's card, the three steps, prizes and questions.

Every text comes from ``sava_loyalty.guide`` (pure, tested); this module only lays it out. The
tiles are plain links: in-page anchors (``#mi-tarjeta``...) or the business's own payment and
WhatsApp links, so there is no custom JavaScript and nothing about the customer goes in a URL.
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
            blocks.quick_actions_html([(t.key, t.title, t.detail, t.url) for t in tiles]),
            unsafe_allow_html=True,
        )
        _anchor(guide.CARD_ANCHOR)
        section("Mi tarjeta")
        progress = phone_lookup(ctx, business, key="inicio")
        _anchor(guide.STEPS_ANCHOR)
        section("Cómo sumo")
        steps = [(s.title, s.detail) for s in guide.earn_steps(rule)]
        st.markdown(blocks.flow_html(steps, guide.steps_done(progress)), unsafe_allow_html=True)
    with side:
        _anchor(guide.PRIZES_ANCHOR)
        section("Mis premios")
        prizes = guide.prizes(rule, progress)
        if prizes:
            st.markdown(
                blocks.prizes_html(
                    [(p.title, p.cost, p.status, p.percent, p.ready) for p in prizes]
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<p class="sava-note">Pronto verás aquí los premios.</p>', unsafe_allow_html=True
            )
        _anchor(guide.FAQ_ANCHOR)
        section("Preguntas frecuentes")
        for question, answer in guide.faq(rule, business):
            with st.expander(question):
                st.markdown(blocks.answer_html(answer), unsafe_allow_html=True)
        with desk_only("programa"):  # phones already have all of this above: keep them short
            program_panel(ctx, business)


def _anchor(name: str) -> None:
    st.markdown(blocks.anchor_html(name), unsafe_allow_html=True)
