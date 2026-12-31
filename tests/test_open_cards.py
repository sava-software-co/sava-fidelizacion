"""The customer's card stays open after a reload without telling the browser who they are."""

from __future__ import annotations

from datetime import timedelta

from sava_loyalty.open_cards import CARD_MINUTES, OpenCards
from sava_loyalty.staff_session import cookie_name, set_cookie_script
from tests.conftest import START

PHONE = "3001112233"


def test_token_opens_only_its_card_and_says_nothing_about_the_customer() -> None:
    cards = OpenCards()
    token = cards.open("uno", PHONE, START)
    assert PHONE not in token
    assert PHONE not in set_cookie_script(cookie_name("uno", "cliente"), token, 60)
    assert cards.phone("uno", token, START) == PHONE
    assert cards.phone("dos", token, START) is None  # another business
    assert cards.phone("uno", "c.inventado", START) is None
    assert cards.phone("uno", None, START) is None


def test_card_closes_by_itself_and_on_request() -> None:
    cards = OpenCards()
    token = cards.open("uno", PHONE, START)
    assert cards.phone("uno", token, START + timedelta(minutes=CARD_MINUTES)) is None
    token = cards.open("uno", PHONE, START)
    cards.close(token)
    cards.close(None)
    assert cards.phone("uno", token, START) is None


def test_memory_is_bounded() -> None:
    cards = OpenCards(limit=2)
    tokens = [cards.open("uno", PHONE, START) for _ in range(3)]
    assert [cards.phone("uno", t, START) for t in tokens] == [None, PHONE, PHONE]
