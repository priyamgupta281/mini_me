"""Notes the assistant keeps when it's asked to: a plain file its owner can open and edit."""

import re
import string
from datetime import date
from pathlib import Path

FILE = "notes.md"
MAX_LENGTH = 1000  # characters in one note
ROOM = 2400  # bytes it sees with each question, about 800 tokens


class NoteError(Exception):
    """The note can't be saved. The message says why, for the assistant."""


def save(private_dir: Path, text: str) -> str:
    """Add a line to the file, and return the note as it was saved."""
    note = " ".join(text.split())
    if not note:
        raise NoteError("There was nothing to save.")
    if len(note) > MAX_LENGTH:
        raise NoteError(f"Too long. Keep it under {MAX_LENGTH} characters.")
    path = private_dir / FILE
    if note in find(private_dir):
        return note  # it's there already
    private_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600)
    path.chmod(0o600)
    with path.open("a", encoding="utf-8") as file:
        file.write(f"- {date.today()}: {note}\n")
    return note


def find(private_dir: Path) -> set[str]:
    """Every note, without its day."""
    return {_strip_day(line) for line in _read(private_dir / FILE)}


def remove(private_dir: Path, note: str) -> None:
    path = private_dir / FILE
    kept = [line for line in _read(path) if _strip_day(line) != note]
    if path.exists():
        path.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8")


def read(private_dir: Path, about: str = "") -> str:
    """The notes, oldest first. If they don't all fit, the ones with most of these words in them,
    then the newest."""
    lines = _read(private_dir / FILE)
    words = {word.strip(string.punctuation) for word in about.casefold().split()}
    words = {word for word in words if len(word) > 2}
    order = sorted(
        range(len(lines)),
        key=lambda i: (sum(word in lines[i].casefold() for word in words), i),
        reverse=True,
    )
    room, kept = ROOM, []
    for i in order:
        if (room := room - len(lines[i].encode()) - 1) < 0:
            break
        kept.append(i)
    text = "\n".join(lines[i] for i in sorted(kept))
    if left := len(lines) - len(kept):
        text += f"\n({left} more notes didn't fit here.)"
    return text


def _strip_day(line: str) -> str:
    return re.sub(r"^- \d{4}-\d\d-\d\d: ", "", line)


def _read(path: Path) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")  # its owner may have edited it
    return [line for line in text.splitlines() if line.strip()]
