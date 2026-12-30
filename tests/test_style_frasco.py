"""The "frasco" look: its own card and stylesheet, and nothing changes for the other businesses."""

from __future__ import annotations

import dataclasses

import pytest

import theme
from sava_loyalty import guide
from sava_loyalty.card import bottle_card_html, bottle_intro_html
from sava_loyalty.models import STYLE_BOTTLE, Business, LoyaltyRule
from sava_loyalty.repository import ExcelRepository

SHOP = Business(id="b", name="Perfumería", style=STYLE_BOTTLE)


def _rule(**changes) -> LoyaltyRule:
    from datetime import UTC, datetime

    base = {
        "id": "r",
        "business_id": "b",
        "version": 1,
        "created_at": datetime(2026, 12, 29, tzinfo=UTC),
        "rule_type": "visit",
        "stamps_required": 4,
        "reward_description": "Perfume gratis",
    }
    return LoyaltyRule(**{**base, **changes})


@pytest.mark.parametrize("filled, pct", [(0, 0), (1, 25), (3, 75), (4, 100), (9, 100)])
def test_bottle_fills_with_every_stamp(filled, pct):
    card = bottle_card_html(filled, 4, "Perfume gratis")
    assert f"--pct:{pct}%" in card and f"{min(filled, 4)}/4" in card
    assert card.count('data-state="filled"') == min(filled, 4)
    assert card.count('data-state="next"') == (1 if filled < 4 else 0)
    assert f'data-full="{1 if pct == 100 else 0}"' in card


@pytest.mark.parametrize("total, cols", [(4, 4), (5, 5), (8, 4), (10, 5), (7, 5)])
def test_seals_make_even_rows(total, cols):
    card = bottle_card_html(1, total, "Perfume")
    assert f"--cols:{cols}" in card and card.count("<li ") == total


def test_card_extras_and_escaping():
    card = bottle_card_html(
        1,
        3,
        "<b>x</b>",
        holder="<i>",
        new_index=0,
        logo='a"b',
        partial=50,
        count="1,5/3",
        note="<n>",
    )
    assert "--pct:50%" in card and "1,5/3" in card and card.count('data-new="1"') == 1
    assert "<b>x</b>" not in card and "<n>" not in card and 'src="a&quot;b"' in card
    assert "<script>" not in bottle_intro_html("<script>")


def test_only_this_look_changes_the_page():
    assert "fr-bottle" in theme.css("#0B0B0C", style=STYLE_BOTTLE)
    for color in ("#D3A840", "#1D4ED8"):
        assert "fr-bottle" not in theme.css(color)
        assert "--fr-foil" not in theme.css(color)
        assert theme.css(color) == theme.css(color, style="")
    assert ".st-emotion-cache" not in theme.css(style=STYLE_BOTTLE)
    assert "__" not in theme.css(style=STYLE_BOTTLE)


def test_texts_of_the_look():
    assert guide.eyebrow(SHOP) == "Llena Tu Frasco"
    assert guide.eyebrow(dataclasses.replace(SHOP, style="")) == "Programa de fidelidad"
    assert guide.bottle_line(_rule()).startswith("Cada sello llena tu frasco. Con 4 sellos")
    assert guide.bottle_line(None) == ""
    points = _rule(rule_type="points", cop_per_point=1000, tiers="10|Premio", stamps_required=10)
    assert guide.bottle_line(points) == ""


def test_style_is_saved_and_old_files_still_open(tmp_path):
    repo = ExcelRepository(tmp_path / "x.xlsx")
    repo.save_business(SHOP)
    assert ExcelRepository(tmp_path / "x.xlsx").get_business().style == STYLE_BOTTLE
    old = {k: v for k, v in SHOP.to_row().items() if k != "style"}
    assert (
        Business.from_row(old).style == "" and Business.from_row({**old, "style": None}).style == ""
    )
    assert Business(id="b", name="Café", style="otro").style == ""
