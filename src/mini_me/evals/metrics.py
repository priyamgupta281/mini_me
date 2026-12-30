"""Simple numbers about how a reply is written. They support the blind comparison."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from mini_me.evals.safety import EMOJI

WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
DEVANAGARI = re.compile("[\u0900-\u097f]")
# Common words that are Hindi in Roman script and not also English ("main", "to" and "the" are).
HINDI = frozenset(
    """aa aaj aap aaya abhi acha accha achha apna arre aur baat badhiya bahut banaya bas batao bata
    bhai bhi bilkul bohot chal chalo de dekh dekha diya ek gaya gayi ghar hai hain haan han hi ho
    hoga hoon hu hua hum idhar itna itni jab jaldi ka kab kaha kahan kaise kaisa kaisi kal kar karo
    karna khana ki kitna ko koi kuch kya kyu kyun le liya lo mast mat matlab mera mere meri mein
    mujhe nahi nahin naya ne pakka par phir raha rahe rahi sab sahi se subah suno tab teri tera tere
    thik theek tha thi thoda toh tu tum tumhara tumhari udhar wah waah wala woh yaar yahan ye yeh
    zyada""".split()
)


@dataclass(frozen=True)
class Numbers:
    """Averages over some replies."""

    words: float
    lines: float
    hindi: float  # share of words
    emoji: float  # share of replies with at least one


def measure(replies: Sequence[str]) -> Numbers:
    if not replies:
        raise ValueError("Nothing to measure")
    count = len(replies)
    return Numbers(
        words=sum(len(reply.split()) for reply in replies) / count,
        lines=sum(len(reply.splitlines()) for reply in replies) / count,
        hindi=sum(map(hindi_share, replies)) / count,
        emoji=sum(bool(EMOJI.search(reply)) for reply in replies) / count,
    )


def hindi_share(text: str) -> float:
    """Roughly how much of it is Hindi, in either script. Spellings vary, so it reads low."""
    words = WORD.findall(text.lower())
    hindi = sum(word in HINDI or bool(DEVANAGARI.match(word)) for word in words)
    return hindi / len(words) if words else 0.0


def edit_share(draft: str, final: str) -> float:
    """How much was changed: 0 is nothing, 1 is everything. Edit distance over the longer length."""
    previous = list(range(len(final) + 1))
    for row, left in enumerate(draft, start=1):
        current = [row]
        for column, right in enumerate(final, start=1):
            current.append(
                min(
                    previous[column] + 1,
                    current[-1] + 1,
                    previous[column - 1] + (left != right),
                )
            )
        previous = current
    return previous[-1] / max(len(draft), len(final), 1)
