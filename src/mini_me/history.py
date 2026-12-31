"""The assistant's saved chats. They have a database of their own, apart from the replies."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from mini_me.store import open_database

DB_NAME = "assistant.db"
SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE exchanges (
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- never used again, because the page shows photos by it
    chat INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    cut INTEGER NOT NULL,
    notes TEXT NOT NULL,
    file_name TEXT,
    file_is_photo INTEGER,
    file BLOB
) STRICT;
"""


@dataclass
class File:
    """A photo, as a JPEG, or a text file."""

    name: str = field(repr=False)
    data: bytes = field(repr=False)
    is_photo: bool


@dataclass
class Exchange:
    question: str = field(repr=False)
    answer: str = field(default="", repr=False)
    cut: bool = False  # it reached the length limit
    file: File | None = None
    notes: list[str] = field(default_factory=list, repr=False)  # the ones it saved
    id: int | None = None  # once it's saved


@dataclass
class Saved:
    chat: int
    title: str = field(repr=False)
    updated_at: str


class History:
    """Use as a context manager: `with History(settings.private_dir) as history: ...`"""

    def __init__(self, private_dir: Path):
        self._db = open_database(private_dir / DB_NAME)
        try:
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                self._db.executescript(
                    f"BEGIN; {SCHEMA} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;"
                )
            elif version != SCHEMA_VERSION:
                raise RuntimeError(f"Assistant database version {version} is not supported")
        except Exception:
            self._db.close()
            raise

    def __enter__(self) -> "History":
        return self

    def __exit__(self, *_) -> None:
        self._db.close()

    def add(self, chat: int | None, exchange: Exchange) -> int:
        """Save it, in a new chat if there isn't one yet. Returns the chat."""
        file = exchange.file
        with self._db:
            if chat is None:
                last = self._db.execute("SELECT COALESCE(MAX(chat), 0) FROM exchanges").fetchone()
                chat = last[0] + 1
            exchange.id = self._db.execute(
                """INSERT INTO exchanges (chat, created_at, question, answer, cut, notes,
                       file_name, file_is_photo, file)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    chat,
                    datetime.now(UTC).isoformat(),
                    exchange.question,
                    exchange.answer,
                    exchange.cut,
                    json.dumps(exchange.notes, ensure_ascii=False),
                    file and file.name,
                    file and file.is_photo,
                    file and file.data,
                ),
            ).lastrowid
        assert chat is not None  # for mypy
        return chat

    def get(self, chat: int) -> list[Exchange]:
        rows = self._db.execute("SELECT * FROM exchanges WHERE chat = ? ORDER BY id", (chat,))
        return [
            Exchange(
                question=row["question"],
                answer=row["answer"],
                cut=bool(row["cut"]),
                file=File(row["file_name"], row["file"], bool(row["file_is_photo"]))
                if row["file"] is not None
                else None,
                notes=json.loads(row["notes"]),
                id=row["id"],
            )
            for row in rows
        ]

    def get_chats(self) -> list[Saved]:
        """Every chat, the newest first, called by its first message."""
        rows = self._db.execute(
            """SELECT first.chat, first.question, first.file_name, last.created_at
               FROM (SELECT MIN(id) AS a, MAX(id) AS z FROM exchanges GROUP BY chat)
               JOIN exchanges AS first ON first.id = a JOIN exchanges AS last ON last.id = z
               ORDER BY z DESC"""
        )
        return [
            Saved(row["chat"], row["question"] or row["file_name"], row["created_at"])
            for row in rows
        ]

    def get_photo(self, exchange_id: int) -> bytes | None:
        row = self._db.execute(
            "SELECT file FROM exchanges WHERE id = ? AND file_is_photo", (exchange_id,)
        ).fetchone()
        return row and row["file"]

    def delete(self, chat: int | None = None) -> int:
        """Delete one chat, or all of them. Returns how many went."""
        with self._db:
            count = self._db.execute(
                "SELECT COUNT(DISTINCT chat) FROM exchanges WHERE ? IS NULL OR chat = ?",
                (chat, chat),
            ).fetchone()[0]
            self._db.execute("DELETE FROM exchanges WHERE ? IS NULL OR chat = ?", (chat, chat))
        return count
