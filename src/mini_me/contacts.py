"""The owner's contacts: who is a friend, family or work. Kept in private/contacts.txt."""

import os
from pathlib import Path

from mini_me.types import Audience

FILE = "contacts.txt"
OTHER_WORDS = {
    "friends": Audience.FRIEND,
    "coworker": Audience.WORK,
    "co-worker": Audience.WORK,
    "co worker": Audience.WORK,
    "colleague": Audience.WORK,
    "office": Audience.WORK,
}


class ContactsError(Exception):
    """The file can't be used. Messages give line numbers, never names."""


def to_audience(text: str) -> Audience | None:
    word = _key(text)
    return Audience(word) if word in set(Audience) else OTHER_WORDS.get(word)


class Contacts:
    """Lines such as "Asha = friend". Blank lines, and lines starting with #, are ignored."""

    def __init__(self, private_dir: Path):
        self.path = private_dir / FILE
        self._people: dict[str, tuple[str, Audience]] = {}
        for number, line in enumerate(self._lines(), start=1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, _, kind = line.rpartition("=")
            audience = to_audience(kind)
            if not name.strip() or audience is None:
                raise ContactsError(
                    f"Line {number}: write it as Name = friend, Name = family or Name = work"
                )
            if self._people.get(_key(name), (None, audience))[1] is not audience:
                raise ContactsError(f"Line {number}: this name is already listed as something else")
            self._people[_key(name)] = (name.strip(), audience)

    def _lines(self) -> list[str]:
        try:
            return self.path.read_text(encoding="utf-8-sig").splitlines()
        except FileNotFoundError:
            return []
        except (OSError, UnicodeDecodeError):
            raise ContactsError("Can't read it as a plain text file") from None

    def find(self, name: str) -> Audience | None:
        return self._people.get(_key(name), (None, None))[1]

    def people(self) -> list[tuple[str, Audience]]:
        """Everyone, by name."""
        return sorted(self._people.values(), key=lambda person: person[0].casefold())

    def names(self) -> list[str]:
        return [name for name, _ in self._people.values()]

    def save(self, name: str, audience: Audience) -> None:
        """Add a person, or change what they're listed as. Other lines stay as they are."""
        name = " ".join(name.split())
        kept = [
            line
            for line in self._lines()
            if line.lstrip().startswith("#") or _key(line.rpartition("=")[0]) != _key(name)
        ]
        # Written beside the old file, then swapped in, so a crash can't lose the contacts.
        new = self.path.with_name(FILE + ".new")
        new.touch(mode=0o600)
        new.write_text("\n".join([*kept, f"{name} = {audience}"]) + "\n", encoding="utf-8")
        os.replace(new, self.path)
        self._people[_key(name)] = (name, audience)


def _key(text: str) -> str:
    return " ".join(text.split()).casefold()
