from datetime import UTC, datetime

from mini_me.types import Audience, Draft, Example, Origin, Pair, Speaker, Status, Turn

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
