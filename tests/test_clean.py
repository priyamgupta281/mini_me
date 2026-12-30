from collections import Counter

import pytest

from mini_me.clean import Conversation, drop_repeats, flags, make_pairs, resolve, tidy
from mini_me.types import Origin, Pair, Speaker, Turn


def pairs_from(*turns, names=()):
    """Turns are written as "me: text" or "them: text"."""
    skipped = Counter()
    parsed = []
    for turn in turns:
        who, text = turn.split(": ", 1)
        parsed.append(Turn(speaker=Speaker.ME if who == "me" else Speaker.OTHER, text=text))
    return make_pairs(Conversation("c", Origin.REAL, tuple(parsed)), "f", names, skipped), skipped


def test_bursts_are_joined_and_keep_their_line_breaks():
    [pair], _ = pairs_from("them: kal?", "them: bata na", "me: haan", "me: 11 baje\nchalega")
    assert pair.incoming == "kal?\nbata na"
    assert pair.my_reply == "haan\n11 baje\nchalega"
    assert pair.origin is Origin.REAL


def test_context_is_the_five_turns_before():
    turns = [f"{'them' if n % 2 == 0 else 'me'}: t{n}" for n in range(10)]
    pairs, _ = pairs_from(*turns)
    assert [turn.text for turn in pairs[-1].context] == ["t3", "t4", "t5", "t6", "t7"]
    assert pairs[-1].incoming == "t8"


@pytest.mark.parametrize(
    "noise",
    ["<Media omitted>", "This message was deleted", "[sends meme]", "https://example.com/x", "  "],
)
def test_noise_is_left_out(noise):
    pairs, skipped = pairs_from(f"them: {noise}", "me: haha")
    assert pairs == []
    assert skipped.total() == 2  # the noise, and the reply with nothing to answer


def test_a_pair_with_a_secret_is_dropped_everywhere():
    pairs, _ = pairs_from("them: password?", "me: password hai Tiger@123", "them: ok", "me: done")
    [pair] = pairs
    assert pair.my_reply == "done"
    assert "Tiger" not in str([turn.text for turn in pair.context])


def test_details_are_hidden_in_every_part():
    pairs, _ = pairs_from(
        "them: Asha 98765 43210", "me: ok Asha", "them: x", "me: y", names=["Asha"]
    )
    texts = [t for p in pairs for t in (p.incoming, p.my_reply, *(c.text for c in p.context))]
    assert "[NAME] [PHONE]" in texts
    assert not any("Asha" in text or "98765" in text for text in texts)


def test_tidy_removes_control_characters_but_not_emoji():
    assert tidy(" hi\x1b[31m \r\n\n 👨‍👩‍👧 ") == "hi[31m\n👨‍👩‍👧"


def pair(incoming, reply):
    return Pair(source="f", conversation_id="c", incoming=incoming, my_reply=reply)


def test_near_copies_are_dropped_but_different_replies_kept():
    skipped = Counter()
    pairs = [pair("Kal?", "haan"), pair("kal", "Haaan!!"), pair("kal?", "nahi")]
    assert drop_repeats(pairs, [], skipped) == [pairs[0], pairs[2]]
    assert drop_repeats(pairs, pairs, skipped) == []


def test_the_same_short_reply_is_kept_three_times_at_most():
    pairs = [pair(word, "haan") for word in ("a", "b", "c", "d", "e")]
    assert len(drop_repeats(pairs, [], Counter())) == 3
    assert len(drop_repeats(pairs[2:], pairs[:2], Counter())) == 0 + 1


def test_emoji_replies_are_told_apart():
    assert len(drop_repeats([pair("a", "😂"), pair("a", "❤️")], [], Counter())) == 2


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("kal pakka", ["promise"]),
        ("bhej dunga", ["promise"]),
        ("₹500 de", ["money"]),
        ("ok [Friend]", ["placeholder"]),
        ("main aaunga/aaungi", ["promise", "unresolved wording"]),
        ("24/7 and/or 10/12", []),
        ("haan theek hai", []),
    ],
)
def test_flags(reply, expected):
    assert flags(reply) == expected


def test_choices_are_resolved_to_one_side():
    text = "main raha/rahi hoon, bhej dunga/dungi and/or 24/7"
    assert resolve(text, 1) == "main raha hoon, bhej dunga and/or 24/7"
    assert resolve(text, 2) == "main rahi hoon, bhej dungi and/or 24/7"
