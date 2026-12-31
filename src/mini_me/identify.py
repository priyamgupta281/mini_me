"""Asks whether a chat is with a friend, family or work."""

from mini_me.types import Audience

CHANGE = "/to "
OTHER_WORDS = {
    "friends": Audience.FRIEND,
    "coworker": Audience.WORK,
    "co-worker": Audience.WORK,
    "co worker": Audience.WORK,
    "colleague": Audience.WORK,
    "office": Audience.WORK,
}


def ask_audience() -> Audience:
    """Ask until the answer is one of the three."""
    while (answer := input("\nFriend, family or work? ").strip()) != "/exit":
        if audience := to_audience(answer):
            return audience
        print("Type friend, family or work. The message comes next.")
    raise EOFError  # the same as Ctrl-D


def to_audience(text: str) -> Audience | None:
    word = " ".join(text.split()).casefold()
    return Audience(word) if word in set(Audience) else OTHER_WORDS.get(word)


def read_change(line: str) -> Audience | None:
    """The audience in a command such as "/to family", or None if it isn't one."""
    return to_audience(line[len(CHANGE) :]) if line.lower().startswith(CHANGE) else None
