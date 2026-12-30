from dataclasses import replace

import pytest

from mini_me.select import pick_examples
from mini_me.store import Store
from mini_me.types import Audience, Origin, Pair, Split, Status

GOOD = Pair(
    source="f",
    conversation_id="good",
    incoming="kal?",
    my_reply="haan",
    status=Status.APPROVED,
    audience=Audience.FRIEND,
)


@pytest.fixture
def pick(tmp_path):
    with Store(tmp_path / "private") as store:

        def run(*pairs, max_tokens=1000):
            store.add_pairs(pairs)
            picked = pick_examples(store, Audience.FRIEND, max_tokens)
            return [example.pair.conversation_id for example in picked]

        yield run


@pytest.mark.parametrize("status", [Status.PENDING, Status.REJECTED])
def test_unapproved_examples_are_never_picked(pick, status):
    assert pick(replace(GOOD, status=status, origin=Origin.REAL)) == []


@pytest.mark.parametrize(
    "other",
    [
        replace(GOOD, audience=Audience.WORK),
        replace(GOOD, audience=None),
        replace(GOOD, split=Split.TEST),
    ],
)
def test_other_audiences_and_test_pairs_are_never_picked(pick, other):
    assert pick(other) == []


def test_the_owners_own_words_come_first(pick):
    assert pick(
        GOOD,
        replace(GOOD, conversation_id="rewritten", status=Status.REWRITTEN),
        replace(GOOD, conversation_id="real", origin=Origin.REAL),
    ) == ["real", "rewritten", "good"]


def test_only_what_fits_is_picked(pick):
    long = replace(GOOD, conversation_id="long", my_reply="x" * 900, origin=Origin.REAL)
    assert pick(long, GOOD, max_tokens=100) == ["good"]
    assert pick(max_tokens=0) == []
