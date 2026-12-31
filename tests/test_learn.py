"""Learning from replies the owner sent. Invented messages only."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from mini_me import cli
from mini_me.learn import LEARNED, learn
from mini_me.recall import EARLIER
from mini_me.select import USABLE, pick_examples
from mini_me.store import Store
from mini_me.types import Audience, Draft, Origin, Status

FRIEND = Audience.FRIEND


@pytest.fixture
def store():
    with Store(Path("private")) as store:
        yield store


def draft(**changes):
    fields = {
        "incoming": "got the job!!",
        "text": "congrats!",
        "model": "m",
        "style_version": "v",
        "audience": FRIEND,
        "created_at": datetime.now(UTC),
    }
    return Draft(**fields | changes)


def learned(store):
    return [(p.incoming, p.my_reply) for p in store.get_pairs(statuses=USABLE)]


def test_a_sent_reply_becomes_an_example_for_the_same_people(store):
    assert learn(store, draft(), "LESGOOO\nproud of you", 1)
    [pair] = store.get_pairs(audience=FRIEND)
    assert (pair.incoming, pair.my_reply) == ("got the job!!", "LESGOOO\nproud of you")
    assert (pair.source, pair.status, pair.origin) == (LEARNED, Status.REWRITTEN, Origin.REAL)
    assert store.get_pairs(audience=Audience.WORK) == []


def test_your_own_words_come_before_a_draft_you_accepted(store):
    learn(store, draft(incoming="one"), "congrats!", 1)
    learn(store, draft(incoming="two"), "wohooo", 2)
    examples = pick_examples(store, FRIEND, 1000)
    assert [example.pair.my_reply for example in examples] == ["wohooo", "congrats!"]


@pytest.mark.parametrize(
    ("changes", "final"),
    [
        ({"text": "[need: which gym?]"}, "the one near the park"),
        ({"from_note": True}, "nahi yaar, thak gaya hu"),
        ({"model": EARLIER}, "congrats!"),
        ({}, "nice, I'll call you tonight"),
        ({}, "party pe 5k uda denge"),
        ({}, "call me on 98765 43210"),
        ({"incoming": "482913 is your OTP"}, "ok"),
        ({}, "my password is tiger123"),
        ({"incoming": "are you a bot?", "text": "an AI helps me"}, "nope, it's me"),
        ({}, "no AI here bro"),
    ],
)
def test_what_is_only_true_once_or_unsafe_is_left_out(store, changes, final):
    assert not learn(store, draft(**changes), final, 1)
    assert store.get_pairs() == []


def test_details_in_their_message_are_hidden(store):
    assert learn(store, draft(incoming="new number: 98765 43210"), "saved", 1)
    assert learned(store) == [("new number: [PHONE]", "saved")]


def test_the_same_thing_is_learned_once(store):
    assert learn(store, draft(), "congrats!", 1)
    assert not learn(store, draft(incoming="Got the job"), "Congrats!!", 2)


@pytest.mark.parametrize("option", ["--learned", "--drafts"])
def test_it_can_be_undone_without_touching_your_imports(store, monkeypatch, option):
    learn(store, draft(incoming="UNIQUEWORD"), "congrats!", 1)
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")
    assert cli.main(["forget", option]) == 0
    assert store.get_pairs() == []
    assert b"UNIQUEWORD" not in Path("private/mini_me.db").read_bytes()
