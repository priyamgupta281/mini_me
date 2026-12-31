"""Picks which of the owner's examples go in the prompt."""

from collections.abc import Mapping

from mini_me.agent import estimate_tokens
from mini_me.store import Store
from mini_me.types import Audience, Example, Origin, Split, Status

USABLE = (Status.APPROVED, Status.REWRITTEN)
MAX_SIMILAR = 8


def as_text(example: Example) -> str:
    """How an example looks in the prompt."""
    return f"Message: {example.pair.incoming}\nReply: {example.pair.my_reply}"


def pick_examples(
    store: Store,
    audience: Audience,
    max_tokens: int,
    similarity: Mapping[int, float] | None = None,
) -> list[Example]:
    """Approved examples for this audience that fit.

    With `similarity` (by pair id), the few most like the new message, most similar first.
    Without it, as many as fit, the closest to the owner's own words first.
    """
    pairs = store.get_pairs(statuses=USABLE, audience=audience, split=Split.TRAIN)
    pairs.sort(key=lambda pair: (pair.origin is not Origin.REAL, pair.status is Status.APPROVED))
    if similarity is not None:
        pairs = [pair for pair in pairs if pair.saved_id in similarity]
        pairs.sort(key=lambda pair: -similarity[pair.saved_id])  # ties keep the order above
    picked: list[Example] = []
    used = 0
    for pair in pairs:
        if similarity is not None and len(picked) == MAX_SIMILAR:
            break
        example = Example(pair=pair, similarity=similarity[pair.saved_id] if similarity else None)
        size = estimate_tokens(as_text(example) + "\n\n")
        if used + size <= max_tokens:
            picked.append(example)
            used += size
    return picked
