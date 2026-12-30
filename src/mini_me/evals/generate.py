"""Writes replies to the same messages with each setup."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from pydantic_ai.exceptions import AgentRunError
from pydantic_ai.models import Model

from mini_me.agent import build_agent
from mini_me.clean import simplify, tidy
from mini_me.config import Settings
from mini_me.draft import TooLongError, make_draft
from mini_me.embed import EmbedError
from mini_me.prompt import Instructions
from mini_me.retrieve import find_similar
from mini_me.select import MAX_SIMILAR, USABLE
from mini_me.store import Store
from mini_me.types import Audience, Split, Turn

# The baseline: the least that makes the model write a reply instead of acting as an assistant.
PLAIN_PROMPT = "Write a reply to this chat message. Give only the reply."


class Setup(StrEnum):
    PLAIN = "plain model"
    STYLE = "your style"
    EXAMPLES = "style + examples"
    SIMILAR = "style + similar examples"


@dataclass(frozen=True)
class Round:
    """One message, and each setup's reply to it."""

    message: str
    replies: dict[Setup, str] = field(repr=False)


@dataclass(frozen=True)
class Writer:
    """Everything needed to write a reply."""

    model: Model
    settings: Settings
    instructions: Instructions
    store: Store
    audience: Audience
    can_search: bool

    def setups(self) -> list[Setup]:
        """The setups that can differ. Few examples all fit, so searching them changes nothing."""
        count = len(self.examples())
        setups = [Setup.PLAIN, Setup.STYLE]
        if count:
            setups.append(Setup.EXAMPLES)
        if count > MAX_SIMILAR and self.can_search:
            setups.append(Setup.SIMILAR)
        return setups

    def examples(self) -> list:
        return self.store.get_pairs(statuses=USABLE, audience=self.audience, split=Split.TRAIN)

    def write(self, setup: Setup, message: str, context: Sequence[Turn] = ()) -> str:
        if setup is Setup.PLAIN:
            return tidy(build_agent(self.model, PLAIN_PROMPT).run_sync(message).output)
        similarity = None  # as many examples as fit
        if setup is Setup.STYLE:
            similarity = {}  # none
        elif setup is Setup.SIMILAR:
            similarity = find_similar(self.store, self.settings, message)
        return make_draft(
            self.model,
            self.settings,
            self.instructions,
            self.store,
            self.audience,
            message,
            context,
            similarity,
        ).text

    def write_as_reply_does(self, message: str, context: Sequence[Turn] = ()) -> str:
        """The way `mini_me reply` writes it."""
        setup = Setup.SIMILAR if self.can_search else Setup.EXAMPLES
        return self.write(setup, message, context)


def new_messages(messages: Iterable[str], writer: Writer) -> list[str]:
    """Leave out any message that's also one of the examples: its answer is in the prompt."""
    known = {simplify(pair.incoming) for pair in writer.examples()}
    return [message for message in messages if simplify(message) not in known]


def play(
    writer: Writer, messages: Sequence[str], progress: Callable[[int], None] = lambda done: None
) -> list[Round]:
    """Every setup's reply to every message. A message is left out if any setup fails on it."""
    rounds = []
    for done, message in enumerate(messages, start=1):
        try:
            replies = {setup: writer.write(setup, message) for setup in writer.setups()}
        except (AgentRunError, EmbedError, TooLongError):
            replies = {}
        if replies and all(replies.values()):
            rounds.append(Round(message, replies))
        progress(done)
    return rounds
