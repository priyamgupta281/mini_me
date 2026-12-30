"""Reads example conversations: JSON records, one per line, possibly among other text."""

import json
import re
from collections import Counter
from pathlib import Path

from mini_me.clean import Conversation
from mini_me.types import Origin, Speaker, Turn

SPEAKERS = {
    "assistant": Speaker.ME,
    "me": Speaker.ME,
    "user": Speaker.OTHER,
    "other": Speaker.OTHER,
}
REAL = {"real", "observed"}
UNSURE = {"synthetic", "invented", "generated", "inferred", "confirm", "not", "based", "unknown"}


def read_examples(path: Path, skipped: Counter) -> list[Conversation]:
    """Return the conversations. Any other text in the file is ignored, not even counted."""
    conversations = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        line = line.strip().rstrip(",")
        if not line.startswith("{"):
            continue
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            skipped["records: broken JSON"] += 1
            continue
        conversation = _to_conversation(record, number)
        if conversation is None:
            skipped["records: layout not recognised"] += 1
        else:
            conversations.append(conversation)
    return conversations


def _to_conversation(record: dict, number: int) -> Conversation | None:
    messages, metadata = record.get("messages"), record.get("metadata")
    if not isinstance(messages, list):
        return None
    if not isinstance(metadata, dict):
        metadata = {}

    turns = []
    for message in messages:
        if not isinstance(message, dict):
            return None
        role, content = str(message.get("role")).lower(), message.get("content")
        if role == "system":
            continue
        if role not in SPEAKERS or not isinstance(content, str):
            return None
        turns.append(Turn(speaker=SPEAKERS[role], text=content))
    if not turns:
        return None
    return Conversation(
        id=str(metadata.get("id") or f"line {number}"),
        origin=_origin(metadata.get("source")),
        turns=tuple(turns),
    )


def _origin(source: object) -> Origin:
    """Real only if the record plainly says so. Anything unclear counts as invented."""
    words = set(re.findall(r"[a-z]+", str(source).lower()))
    return Origin.REAL if words & REAL and not words & UNSURE else Origin.INVENTED
