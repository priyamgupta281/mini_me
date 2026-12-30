"""Bringing conversations into the database. Reports hold counts only, never message text."""

from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from mini_me.clean import drop_repeats, make_pairs
from mini_me.importers.examples import read_examples
from mini_me.store import Store
from mini_me.types import Origin


@dataclass(frozen=True)
class Report:
    conversations: int
    real: int
    invented: int
    skipped: Counter


def import_file(store: Store, path: Path, names: Collection[str] = ()) -> Report:
    skipped: Counter = Counter()
    conversations = read_examples(path, skipped)
    pairs = [
        pair
        for conversation in conversations
        for pair in make_pairs(conversation, path.name, names, skipped)
    ]
    new = drop_repeats(pairs, store.get_pairs(), skipped)
    added = store.add_pairs(new)
    # Only a pair that was rewritten since can get this far and already be stored.
    if added < len(new):
        skipped["replies: already here, or nearly the same"] += len(new) - added
    counts = Counter(pair.origin for pair in store.get_pairs()[-added:] if added)
    return Report(len(conversations), counts[Origin.REAL], counts[Origin.INVENTED], skipped)
