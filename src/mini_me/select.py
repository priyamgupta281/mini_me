"""Picks which of the owner's examples go in the prompt."""

from mini_me.agent import estimate_tokens
from mini_me.store import Store
from mini_me.types import Audience, Example, Origin, Split, Status

USABLE = (Status.APPROVED, Status.REWRITTEN)


def pick_examples(store: Store, audience: Audience, max_tokens: int) -> list[Example]:
    """Approved examples for this audience that fit, the closest to the owner's own words first."""
    pairs = store.get_pairs(statuses=USABLE, audience=audience, split=Split.TRAIN)
    pairs.sort(key=lambda pair: (pair.origin is not Origin.REAL, pair.status is Status.APPROVED))
    picked, used = [], 0
    for pair in pairs:
        size = estimate_tokens(f"Message: {pair.incoming}\nReply: {pair.my_reply}\n\n")
        if used + size <= max_tokens:
            picked.append(Example(pair=pair))
            used += size
    return picked
