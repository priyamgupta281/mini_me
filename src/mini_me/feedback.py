"""Saves what the owner did with a draft. Personal details are hidden first, as in an import."""

from dataclasses import replace

from mini_me.masking import has_secret, mask
from mini_me.store import Store
from mini_me.types import Decision, Draft

WITHHELD = "[not saved: password, key or code]"


def make_safe(text: str) -> str:
    """How a message is saved: details hidden, or left out if it holds a secret."""
    return WITHHELD if has_secret(text) else mask(text)


def save_decision(
    store: Store,
    draft: Draft,
    decision: Decision,
    *,
    final_text: str | None = None,
    reason: str | None = None,
) -> int:
    """Save the draft with its decision, and return its id.

    `final_text` is what the owner will send, if anything.
    """
    draft_id = store.add_draft(
        replace(
            draft,
            incoming=make_safe(draft.incoming),
            text=make_safe(draft.text),
            context=tuple(replace(turn, text=make_safe(turn.text)) for turn in draft.context),
        )
    )
    store.add_feedback(
        draft_id,
        decision,
        final_text=make_safe(final_text) if final_text else None,
        reason=make_safe(reason) if reason else None,
    )
    return draft_id
