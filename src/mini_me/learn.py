"""Turns a reply the owner sent into an example of how they write."""

import re
from collections import Counter

from mini_me.clean import drop_repeats, flags
from mini_me.masking import TAG, has_secret, mask
from mini_me.recall import EARLIER
from mini_me.store import Store
from mini_me.types import Draft, Origin, Pair, Status

LEARNED = "learned from your replies"  # the source, where an import has its file name
ABOUT_AI = re.compile(r"\b(?:ai|bots?|robot|chat ?gpt|automated|automatic)\b", re.I)


def learn(store: Store, draft: Draft, final_text: str, draft_id: int) -> bool:
    """Add it to the examples, unless it says something only true once. Returns whether it did.

    Left out: anything the owner had to answer themselves, which isn't about style, and replies
    with a promise, money or a hidden detail, which a later draft could copy. Also anything about
    an AI, so it can't learn to deny being one.
    """
    if draft.from_note or draft.model == EARLIER or flags(draft.text) or flags(final_text):
        return False
    if has_secret(draft.incoming) or has_secret(final_text) or TAG.search(mask(final_text)):
        return False
    if any(ABOUT_AI.search(text) for text in (draft.incoming, draft.text, final_text)):
        return False
    edited = final_text != draft.text
    pair = Pair(
        source=LEARNED,
        conversation_id=f"draft {draft_id}",
        incoming=mask(draft.incoming),
        my_reply=final_text,
        # An edit is the owner's own words, so it's preferred over a draft they only accepted.
        origin=Origin.REAL if edited else Origin.INVENTED,
        status=Status.REWRITTEN if edited else Status.APPROVED,
        audience=draft.audience,
    )
    return bool(store.add_pairs(drop_repeats([pair], store.get_pairs(), Counter())))
