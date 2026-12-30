"""Turns text into vectors with the local embedding model, so similar messages can be found."""

from collections.abc import Sequence

import numpy as np

from mini_me.config import Settings
from mini_me.doctor import call_ollama

# The formats EmbeddingGemma was trained on. With plain text it often misses the closest message.
QUERY = "task: search result | query: "
STORED = "title: none | text: "
BATCH = 32


class EmbedError(Exception):
    """The vectors couldn't be made. The message never includes the text."""


def embed(settings: Settings, texts: Sequence[str], prefix: str) -> np.ndarray:
    """One row per text, each of length 1, so a dot product is the cosine similarity."""
    rows = []
    for start in range(0, len(texts), BATCH):
        batch = [prefix + text for text in texts[start : start + BATCH]]
        try:
            answer = call_ollama(
                settings, "/api/embed", {"model": settings.embed_model, "input": batch}, timeout=60
            )
            vectors = np.asarray(answer["embeddings"], dtype=np.float32)
        except (OSError, ValueError, KeyError, TypeError):
            raise EmbedError(f"{settings.embed_model} didn't answer") from None
        lengths = np.linalg.norm(vectors, axis=-1, keepdims=True)
        if vectors.ndim != 2 or len(vectors) != len(batch) or not lengths.all():
            raise EmbedError(f"{settings.embed_model} gave an unusable answer")
        rows.append(vectors / lengths)
    return np.concatenate(rows)
