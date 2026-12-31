"""Finds which stored messages are most like a new one. select.py decides which may be used."""

import numpy as np

from mini_me.config import Settings
from mini_me.embed import QUERY, STORED, EmbedError, embed
from mini_me.select import USABLE
from mini_me.store import Store


def update_index(store: Store, settings: Settings) -> int:
    """Make vectors for approved examples that have none yet. Returns how many were made."""
    store.delete_other_embeddings(settings.embed_model)  # left over from a previous model
    done = store.get_embeddings(settings.embed_model)
    new = [pair for pair in store.get_pairs(statuses=USABLE) if pair.saved_id not in done]
    if new:
        vectors = embed(settings, [pair.incoming for pair in new], STORED)
        store.add_embeddings(
            settings.embed_model,
            {pair.saved_id: row.tobytes() for pair, row in zip(new, vectors, strict=True)},
        )
    return len(new)


def find_similar(store: Store, settings: Settings, message: str) -> dict[int, float]:
    """How similar each indexed pair's message is, by pair id. 1 is the same, 0 is unrelated."""
    stored = store.get_embeddings(settings.embed_model)
    if not stored:
        return {}
    [query] = embed(settings, [message], QUERY)
    vectors = [np.frombuffer(raw, dtype=np.float32) for raw in stored.values()]
    if any(vector.shape != query.shape for vector in vectors):
        raise EmbedError(f"{settings.embed_model} has changed since the index was made")
    scores = np.stack(vectors) @ query
    return dict(zip(stored, scores.tolist(), strict=True))
