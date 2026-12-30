"""Turns conversations into pairs worth keeping, and flags what the owner should look at twice."""

import re
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, field

from mini_me.masking import has_secret, mask
from mini_me.types import Origin, Pair, Speaker, Turn

CONTEXT_TURNS = 5
MAX_SAME_REPLY = 3  # keeps "haan" and "lol" without letting them take over

NOISE = re.compile(
    r"<?(?:media|image|video|audio|sticker|gif|document|contact card) omitted>?"
    r"|this message was deleted\.?|you deleted this message\.?"
    r"|\[(?:sends?|sent|shares?|shared) [^\]]*\]"  # [sends meme]
    r"|(?:https?://|www\.)\S+",
    re.I,
)
UNRESOLVED = re.compile(r"(?<![\w/])([^\W\d_]{2,})/([^\W\d_]{2,})(?![\w/])")
NOT_CHOICES = {"and/or", "he/she", "she/he", "his/her", "him/her"}
FLAGS = {
    "promise": re.compile(
        r"\b(?:\w+(?:unga|ungi|oonga|oongi)|i'?ll|i will|promise|pakka|we'?ll)\b", re.I
    ),
    "money": re.compile(
        r"[₹$€£]\s?\d|\b(?:rs\.?|inr|rupees?|rupaye|paise|paisa|lakhs?|salary|loan|udhaar)\b"
        r"|\b\d+k\b",
        re.I,
    ),
    "placeholder": re.compile(r"\[[^\]]+\]"),
}


@dataclass(frozen=True)
class Conversation:
    """One conversation from an import, before it's split into pairs."""

    id: str
    origin: Origin
    turns: tuple[Turn, ...] = field(repr=False)


def tidy(text: str) -> str:
    """Remove stray spaces and control characters, but keep line breaks: they're part of style."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ").split("\n")
    clean = (
        "".join(char for char in line if char.isprintable() or char == "\u200d") for line in lines
    )
    return "\n".join(line.strip() for line in clean if line.strip())


def make_pairs(
    conversation: Conversation, source: str, names: Collection[str], skipped: Counter
) -> list[Pair]:
    """Pair each of my replies with what it answers. Adds what was left out to `skipped`."""
    turns: list[Turn] = []
    for turn in conversation.turns:
        text = tidy(turn.text)
        if not text or NOISE.fullmatch(text):
            skipped["messages: media, links or deleted"] += 1
        elif turns and turns[-1].speaker is turn.speaker:
            turns[-1] = Turn(speaker=turn.speaker, text=f"{turns[-1].text}\n{text}")
        else:
            turns.append(Turn(speaker=turn.speaker, text=text))

    pairs = []
    for index, turn in enumerate(turns):
        if turn.speaker is not Speaker.ME:
            continue
        if index == 0:
            skipped["replies: nothing to answer"] += 1
            continue
        incoming = turns[index - 1].text
        if has_secret(incoming) or has_secret(turn.text):
            skipped["replies: password, key or code"] += 1
            continue
        context = turns[max(0, index - 1 - CONTEXT_TURNS) : index - 1]
        pairs.append(
            Pair(
                source=source,
                conversation_id=conversation.id,
                incoming=mask(incoming, names),
                my_reply=mask(turn.text, names),
                context=tuple(
                    Turn(speaker=earlier.speaker, text=mask(earlier.text, names))
                    for earlier in context
                    if not has_secret(earlier.text)
                ),
                origin=conversation.origin,
            )
        )
    return pairs


def simplify(text: str) -> str:
    """A form in which "Haaan!!" and "haan" are equal."""
    letters = "".join(char for char in text.casefold() if char.isalnum())
    return re.sub(r"(.)\1+", r"\1", letters) or text


def drop_repeats(pairs: list[Pair], stored: list[Pair], skipped: Counter) -> list[Pair]:
    """Leave out near-identical pairs, and more than a few of the same reply."""
    seen = {(simplify(pair.incoming), simplify(pair.my_reply)) for pair in stored}
    replies = Counter(simplify(pair.my_reply) for pair in stored)
    kept = []
    for pair in pairs:
        key = (simplify(pair.incoming), simplify(pair.my_reply))
        if key in seen or replies[key[1]] >= MAX_SAME_REPLY:
            skipped["replies: already here, or nearly the same"] += 1
            continue
        seen.add(key)
        replies[key[1]] += 1
        kept.append(pair)
    return kept


def is_unresolved(text: str) -> bool:
    """Whether it still offers a choice of words, such as "karunga/karungi"."""
    return any(match[0].lower() not in NOT_CHOICES for match in UNRESOLVED.finditer(text))


def resolve(text: str, side: int) -> str:
    """Keep the first (1) or second (2) word of every such choice."""
    return UNRESOLVED.sub(
        lambda match: match[0] if match[0].lower() in NOT_CHOICES else match[side], text
    )


def flags(reply: str) -> list[str]:
    """Reasons to look twice at a reply."""
    found = [name for name, pattern in FLAGS.items() if pattern.search(reply)]
    return found + (["unresolved wording"] if is_unresolved(reply) else [])
