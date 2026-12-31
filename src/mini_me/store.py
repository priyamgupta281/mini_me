"""The local SQLite database. It lives in private/ and only its owner can read it."""

import hashlib
import json
import sqlite3
from collections.abc import Collection, Iterable, Mapping
from datetime import datetime
from pathlib import Path

from mini_me.types import (
    Answer,
    Audience,
    Decision,
    Draft,
    Origin,
    Pair,
    Speaker,
    Split,
    Status,
    Turn,
)

DB_NAME = "mini_me.db"
SCHEMA_VERSION = 3
SCHEMA = """
CREATE TABLE pairs (
    id INTEGER PRIMARY KEY,
    fingerprint TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    timestamp TEXT,
    context TEXT NOT NULL,
    incoming TEXT NOT NULL,
    my_reply TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('real', 'invented')),
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rewritten', 'rejected')),
    audience TEXT CHECK (audience IN ('friend', 'family', 'work')),
    split TEXT NOT NULL CHECK (split IN ('train', 'test'))
) STRICT;
CREATE TABLE embeddings (
    pair_id INTEGER NOT NULL REFERENCES pairs (id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    vector BLOB NOT NULL,
    PRIMARY KEY (pair_id, model)
) STRICT;
CREATE TABLE drafts (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    incoming TEXT NOT NULL,
    context TEXT NOT NULL,
    draft TEXT NOT NULL,
    model TEXT NOT NULL,
    style_version TEXT NOT NULL,
    audience TEXT NOT NULL CHECK (audience IN ('friend', 'family', 'work')),
    example_ids TEXT NOT NULL,
    person TEXT,
    question TEXT
) STRICT;
CREATE TABLE feedback (
    draft_id INTEGER PRIMARY KEY REFERENCES drafts (id) ON DELETE CASCADE,
    decision TEXT NOT NULL CHECK (decision IN ('accept', 'edit', 'reject')),
    final_text TEXT,
    reason TEXT
) STRICT;
"""


def _context_to_json(context: tuple[Turn, ...]) -> str:
    return json.dumps([[turn.speaker, turn.text] for turn in context], ensure_ascii=False)


def _context_from_json(raw: str) -> tuple[Turn, ...]:
    return tuple(Turn(speaker=Speaker(speaker), text=text) for speaker, text in json.loads(raw))


def _fingerprint(pair: Pair) -> str:
    """Identify a pair by its original content, so a rewritten one is still recognised.

    The source is left out: the same chat under a new file name is still the same chat.
    """
    parts = [
        pair.conversation_id,
        pair.timestamp.isoformat() if pair.timestamp else None,
        _context_to_json(pair.context),
        pair.incoming,
        pair.my_reply,
    ]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def _pair_from_row(row: sqlite3.Row) -> Pair:
    return Pair(
        id=row["id"],
        source=row["source"],
        conversation_id=row["conversation_id"],
        timestamp=datetime.fromisoformat(row["timestamp"]) if row["timestamp"] else None,
        context=_context_from_json(row["context"]),
        incoming=row["incoming"],
        my_reply=row["my_reply"],
        origin=Origin(row["origin"]),
        status=Status(row["status"]),
        audience=Audience(row["audience"]) if row["audience"] else None,
        split=Split(row["split"]),
    )


class Store:
    """Use as a context manager: `with Store(settings.private_dir) as store: ...`"""

    def __init__(self, private_dir: Path):
        private_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = private_dir / DB_NAME
        self.path.touch(mode=0o600)
        self.path.chmod(0o600)  # also tightens a file that already existed
        self._db = sqlite3.connect(self.path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("PRAGMA secure_delete = ON")  # overwrite deleted messages on disk
        try:
            self._prepare_schema()
        except Exception:
            self._db.close()
            raise

    def _prepare_schema(self) -> None:
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            self._db.executescript(
                f"BEGIN; {SCHEMA} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;"
            )
        elif version in (1, 2):
            # Version 2 added who asked, and version 3 what they asked.
            missing = ("person", "question")[version - 1 :]
            columns = " ".join(f"ALTER TABLE drafts ADD COLUMN {name} TEXT;" for name in missing)
            self._db.executescript(
                f"BEGIN; {columns} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;"
            )
        elif version != SCHEMA_VERSION:
            raise RuntimeError(f"Database version {version} is not supported by this mini_me")

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *_) -> None:
        self._db.close()

    def add_pairs(self, pairs: Iterable[Pair]) -> int:
        """Store pairs, skipping ones already here. Returns how many were new."""
        before = self._db.total_changes
        with self._db:
            self._db.executemany(
                """INSERT INTO pairs (fingerprint, source, conversation_id, timestamp, context,
                       incoming, my_reply, origin, status, audience, split)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (fingerprint) DO NOTHING""",
                (
                    (
                        _fingerprint(pair),
                        pair.source,
                        pair.conversation_id,
                        pair.timestamp.isoformat() if pair.timestamp else None,
                        _context_to_json(pair.context),
                        pair.incoming,
                        pair.my_reply,
                        pair.origin,
                        pair.status,
                        pair.audience,
                        pair.split,
                    )
                    for pair in pairs
                ),
            )
        return self._db.total_changes - before

    def get_pairs(
        self,
        *,
        statuses: Collection[Status] = tuple(Status),
        audience: Audience | None = None,
        split: Split | None = None,
    ) -> list[Pair]:
        """List pairs, oldest import first. Filters left out match everything."""
        marks = ", ".join("?" * len(statuses))
        rows = self._db.execute(
            f"""SELECT * FROM pairs
                WHERE status IN ({marks})
                  AND (? IS NULL OR audience = ?)
                  AND (? IS NULL OR split = ?)
                ORDER BY id""",
            (*statuses, audience, audience, split, split),
        )
        return [_pair_from_row(row) for row in rows]

    def review_pair(
        self,
        pair_id: int,
        status: Status,
        *,
        audience: Audience | None = None,
        my_reply: str | None = None,
    ) -> None:
        """Record a review. Anything left out keeps its current value."""
        with self._db:
            cursor = self._db.execute(
                """UPDATE pairs
                   SET status = ?, audience = COALESCE(?, audience),
                       my_reply = COALESCE(?, my_reply)
                   WHERE id = ?""",
                (status, audience, my_reply, pair_id),
            )
        if cursor.rowcount == 0:
            raise KeyError(f"No pair with id {pair_id}")

    def delete_pairs(self, *, source: str | None = None, conversation_id: str | None = None) -> int:
        """Delete pairs matching every filter given, and return how many went."""
        if source is None and conversation_id is None:
            raise ValueError("Give a source or a conversation_id")
        with self._db:
            return self._db.execute(
                """DELETE FROM pairs
                   WHERE (? IS NULL OR source = ?) AND (? IS NULL OR conversation_id = ?)""",
                (source, source, conversation_id, conversation_id),
            ).rowcount

    def add_embeddings(self, model: str, vectors: Mapping[int, bytes]) -> None:
        """Store one vector per pair id, replacing any already there."""
        with self._db:
            self._db.executemany(
                "INSERT OR REPLACE INTO embeddings (pair_id, model, vector) VALUES (?, ?, ?)",
                ((pair_id, model, vector) for pair_id, vector in vectors.items()),
            )

    def get_embeddings(self, model: str) -> dict[int, bytes]:
        """Vectors by pair id, whatever the pair's status. Callers must check that themselves."""
        rows = self._db.execute(
            "SELECT pair_id, vector FROM embeddings WHERE model = ? ORDER BY pair_id", (model,)
        )
        return {row["pair_id"]: row["vector"] for row in rows}

    def delete_other_embeddings(self, model: str) -> None:
        """Delete vectors made by any other model."""
        with self._db:
            self._db.execute("DELETE FROM embeddings WHERE model != ?", (model,))

    def add_draft(self, draft: Draft) -> int:
        """Store a draft and return its id."""
        with self._db:
            return self._db.execute(
                """INSERT INTO drafts (created_at, incoming, context, draft, model,
                       style_version, audience, example_ids, person, question)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    draft.created_at.isoformat(),
                    draft.incoming,
                    _context_to_json(draft.context),
                    draft.text,
                    draft.model,
                    draft.style_version,
                    draft.audience,
                    json.dumps(draft.example_ids),
                    draft.person,
                    draft.question,
                ),
            ).lastrowid

    def get_decisions(
        self, audience: Audience, *, leave_out: str = ""
    ) -> list[tuple[str, Decision, str | None]]:
        """Each draft for this audience, except by one model: the draft, my decision, my version."""
        rows = self._db.execute(
            """SELECT draft, decision, final_text FROM drafts JOIN feedback ON draft_id = id
               WHERE audience = ? AND model != ? ORDER BY id""",
            (audience, leave_out),
        )
        return [(row["draft"], Decision(row["decision"]), row["final_text"]) for row in rows]

    def get_people(self) -> list[str]:
        """Everyone with a saved decision, as they were saved."""
        return [
            row[0]
            for row in self._db.execute(
                "SELECT DISTINCT person FROM drafts WHERE person IS NOT NULL"
            )
        ]

    def get_answers(
        self, *, person: str | None = None, audience: Audience | None = None
    ) -> list[Answer]:
        """Decisions, newest first. Filters left out match everything."""
        rows = self._db.execute(
            """SELECT incoming, final_text, question, created_at
               FROM drafts JOIN feedback ON draft_id = id
               WHERE (? IS NULL OR person = ?) AND (? IS NULL OR audience = ?)
               ORDER BY id DESC""",
            (person, person, audience, audience),
        )
        return [
            Answer(
                incoming=row["incoming"],
                text=row["final_text"],
                question=row["question"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def count_drafts(self) -> int:
        return self._db.execute("SELECT COUNT(*) FROM drafts").fetchone()[0]

    def delete_drafts(self) -> int:
        """Delete every draft and the decision on it, and return how many went."""
        with self._db:
            return self._db.execute("DELETE FROM drafts").rowcount

    def add_feedback(
        self,
        draft_id: int,
        decision: Decision,
        *,
        final_text: str | None = None,
        reason: str | None = None,
    ) -> None:
        """Record what I did with a draft. Each draft gets one decision."""
        with self._db:
            self._db.execute(
                "INSERT INTO feedback (draft_id, decision, final_text, reason) VALUES (?, ?, ?, ?)",
                (draft_id, decision, final_text, reason),
            )
