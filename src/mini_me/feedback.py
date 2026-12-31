"""Saves what the owner did with a draft. Personal details are hidden first, as in an import."""

from collections.abc import Collection
from dataclasses import replace

from mini_me.masking import has_secret, mask
from mini_me.store import Store
from mini_me.types import Decision, Draft

WITHHELD = "[not saved: password, key or code]"


def make_safe(text: str, names: Collection[str]) -> str:
    """How a message is saved: details hidden, or left out if it holds a secret."""
    return WITHHELD if has_secret(text) else mask(text, names)


def save_decision(
    store: Store,
    draft: Draft,
    decision: Decision,
    names: Collection[str],
    *,
    final_text: str | None = None,
    reason: str | None = None,
) -> None:
    """Save the draft with its decision. `final_text` is what the owner will send, if anything."""

    def safe(text: str) -> str:
        return make_safe(text, names)

    draft_id = store.add_draft(
        replace(
            draft,
            incoming=safe(draft.incoming),
            text=safe(draft.text),
            context=tuple(replace(turn, text=safe(turn.text)) for turn in draft.context),
        )
    )
    store.add_feedback(
        draft_id,
        decision,
        final_text=safe(final_text) if final_text else None,
        reason=safe(reason) if reason else None,
    )
