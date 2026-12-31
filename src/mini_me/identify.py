"""Decides whether someone is a friend, family or work: from the contacts, or else their tone."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from pydantic_ai.exceptions import AgentRunError
from pydantic_ai.models import Model

from mini_me.agent import build_agent
from mini_me.contacts import Contacts, to_audience
from mini_me.prompt import Instructions
from mini_me.types import Audience

DEFAULT = Audience.FRIEND
MAX_MESSAGES = 10
MAX_LETTERS = 2000  # plenty to judge tone, and small enough for any context length
CHANGE = "/to "
SIMILAR = 0.8  # Lob and Lobb score 0.86, but so do Sam and Sami: always ask
OTHERS = {
    one: " or ".join(f"{CHANGE}{other}" for other in Audience if other is not one)
    for one in Audience
}


def guess_audience(
    model: Model, instructions: Instructions, messages: Sequence[str]
) -> Audience | None:
    """Judge from their messages alone. None means it isn't clear."""
    text = "\n".join(messages[-MAX_MESSAGES:])[-MAX_LETTERS:]
    try:
        answer = build_agent(model, instructions.guess).run_sync(f"Messages:\n{text}").output
    except AgentRunError:
        return None
    return to_audience(answer.strip().strip("."))


@dataclass
class Person:
    """Who the owner is talking to."""

    name: str = field(default="", repr=False)
    audience: Audience | None = None  # None until it's known or guessed
    certain: bool = False  # from the contacts or the owner, so never guessed again
    messages: list[str] = field(default_factory=list, repr=False)  # what they wrote
    note: str = ""  # news about the last guess, worded for the terminal

    def identify(self, model: Model, instructions: Instructions, message: str) -> Audience:
        """Settle who this is before replying to `message`. Sets `note` when the answer changes."""
        self.note = ""
        if self.certain:
            return self.audience
        guess = guess_audience(model, instructions, [*self.messages, message])
        # An unclear message doesn't undo what earlier ones showed.
        audience = guess or self.audience or DEFAULT
        if guess and guess is not self.audience:
            self.note = (
                f"Sounds like {guess}, going by the tone. To correct it, type {OTHERS[guess]}."
            )
        elif not guess and not self.audience:
            self.note = (
                f"Not clear yet, so assuming {DEFAULT}. To correct it, type {OTHERS[DEFAULT]}."
            )
        self.audience = guess or self.audience
        return audience


def ask_who(contacts: Contacts, question: str, others: Iterable[str] = ()) -> Person:
    """Ask for a name and look it up. An empty name is fine: the tone decides.

    `others` are people already talked to who may not be in the contacts.
    """
    while not is_name(name := " ".join(input(question).split())):
        if name == "/exit":
            raise EOFError  # the same as Ctrl-D
        print("That doesn't look like a name. The message comes next.")
    if similar := find_similar_name(name, [*contacts.names(), *others]):
        if input(f"Did you mean {similar}? (y/n) ").strip().lower() in ("y", "yes"):
            name = similar
    if audience := contacts.find(name):
        print(f"In your contacts as {audience}.")
        return Person(name, audience, certain=True)
    print("Not in your contacts, so their tone will decide." if name else "Their tone will decide.")
    return Person(name)


def find_similar_name(name: str, known: Iterable[str]) -> str | None:
    """The known name this may be a spelling of, or None if it's already known or unlike any."""
    name = name.casefold()
    scores = {other: SequenceMatcher(None, name, other.casefold()).ratio() for other in known}
    if not name or not scores or 1 in scores.values():
        return None
    best = max(scores, key=scores.get)
    return best if scores[best] >= SIMILAR else None


def is_name(text: str) -> bool:
    """Catches a message pasted by habit, and anything the contacts file couldn't hold."""
    return len(text.split()) <= 4 and not text.startswith(("/", "#")) and not set("=?!") & set(text)


def read_change(line: str) -> Audience | None:
    """The audience in a command such as "/to family", or None if it isn't one."""
    return to_audience(line[len(CHANGE) :]) if line.lower().startswith(CHANGE) else None
