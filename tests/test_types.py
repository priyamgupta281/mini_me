from dataclasses import replace
from datetime import UTC, datetime

import pytest

from mini_me.session import Chat, Desk
from mini_me.types import Audience, Decision, Draft, Example, Origin, Pair, Speaker, Status, Turn

TURN = Turn(speaker=Speaker.OTHER, text="secret words")
PAIR = Pair(
    source="fixture",
    conversation_id="c1",
    incoming="secret words",
    my_reply="secret words",
    context=(TURN,),
)
DRAFT = Draft(
    incoming="secret words",
    text="secret words",
    context=(TURN,),
    model="gemma4:12b",
    style_version="v1",
    audience=Audience.FRIEND,
    created_at=datetime(2026, 1, 1, tzinfo=UTC),
)


def test_new_pairs_are_invented_and_unapproved():
    assert PAIR.origin is Origin.INVENTED
    assert PAIR.status is Status.PENDING
    assert PAIR.audience is None


def test_printing_never_shows_message_text():
    for item in (TURN, PAIR, DRAFT, Example(pair=PAIR)):
        assert "secret" not in f"{item!r} {item}"


def test_an_unsaved_pair_has_no_id_to_use():
    assert replace(PAIR, id=3).saved_id == 3
    with pytest.raises(ValueError, match="hasn't been saved"):
        _ = PAIR.saved_id


def test_deciding_without_a_draft_says_so():
    with pytest.raises(ValueError, match="no draft"):
        Desk.decide(None, Chat(Audience.FRIEND), Decision.ACCEPT)
