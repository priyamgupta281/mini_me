"""Drafting for people, one chat each. The terminal and the web page both use this."""

import sys
from dataclasses import dataclass, field, replace
from uuid import uuid4

from pydantic_ai.exceptions import AgentRunError

from mini_me.clean import flags
from mini_me.config import Settings
from mini_me.contacts import Contacts
from mini_me.doctor import find_chat_problem, find_embed_problem
from mini_me.draft import make_draft
from mini_me.embed import EmbedError
from mini_me.feedback import save_decision
from mini_me.identify import Person
from mini_me.masking import NOT_NAMES, load_names
from mini_me.model import get_model
from mini_me.prompt import PromptError, choose_file, load_instructions
from mini_me.recall import as_draft, find_earlier, fingerprint
from mini_me.retrieve import find_similar, update_index
from mini_me.store import Store
from mini_me.types import Audience, Decision, Draft, Speaker, Turn

NAMELESS = "chat:"


class SetupError(Exception):
    """Drafting can't start. The message says what to do, and is safe to show."""


@dataclass
class Chat:
    person: Person = field(default_factory=Person)
    turns: list[Turn] = field(default_factory=list)  # what was really said, oldest first
    draft: Draft | None = None  # waiting for a decision
    shared: bool = False  # earlier answers come from anyone of the same audience
    id: str = field(default_factory=lambda: NAMELESS + uuid4().hex)

    @property
    def whose(self) -> str:
        """Who to save answers under. Without a name, they only count in this chat."""
        return " ".join(self.person.name.casefold().split()) or self.id


class Desk:
    """Everything needed to draft. Use as a context manager, from one thread."""

    def __init__(self, settings: Settings, audience: Audience | None = None):
        """`audience` is the only one that will be used, if that's known."""
        if problem := find_chat_problem(settings):
            raise SetupError(problem)
        path, self.whose = choose_file(settings.private_dir)
        try:
            self.instructions = load_instructions(path)
            for possible in [audience] if audience else Audience:
                self.instructions.for_audience(possible)  # fail now, not after a message
        except PromptError as error:
            raise SetupError(f"Problem in {path}: {error}") from None
        self.settings = settings
        self.model = get_model(settings)
        self.store = Store(settings.private_dir)
        self.can_search = prepare_search(self.store, settings)

    def __enter__(self) -> "Desk":
        return self

    def __exit__(self, *_) -> None:
        self.store.__exit__()

    def contacts(self) -> Contacts:
        """Read again each time, so edits to the file apply at once."""
        return Contacts(self.settings.private_dir)

    def past_people(self) -> list[str]:
        """Names with saved decisions, in case one isn't in the contacts."""
        people = self.store.get_people()
        return [name.title() for name in people if not name.startswith(NAMELESS)]

    def write(self, chat: Chat, message: str) -> Draft:
        """Draft a reply to a new message, or write it again after a correction."""
        audience = chat.person.identify(self.model, self.instructions, message)
        similarity = None
        if self.can_search:
            try:
                similarity = find_similar(self.store, self.settings, message)
            except EmbedError as error:
                _warn_search(error)
        draft = make_draft(
            self.model,
            self.settings,
            self.instructions,
            self.store,
            audience,
            message,
            chat.turns,
            similarity,
        )
        chat.draft = replace(
            self._recall(chat, draft), person=chat.whose, question=fingerprint(message)
        )
        return chat.draft

    def _recall(self, chat: Chat, draft: Draft) -> Draft:
        """Swap a draft that only asks the owner for their earlier answer, if there is one."""
        if not needs_owner(draft):
            return draft
        if chat.shared:
            past = self.store.get_answers(audience=draft.audience)
        else:
            past = self.store.get_answers(person=chat.whose)
        try:
            answer = find_earlier(
                past,
                self.settings,
                self.model,
                self.instructions,
                draft.incoming,
                self._names(chat),
                self.can_search,
            )
        except (EmbedError, AgentRunError):  # asking again is always safe
            print("Couldn't look for an earlier answer.", file=sys.stderr)
            return draft
        return as_draft(draft, answer) if answer else draft

    def _names(self, chat: Chat) -> list[str]:
        """Names to hide. This person may not be in the contacts."""
        names, name = load_names(self.settings.private_dir), chat.person.name
        return [*names, name] if name and name.casefold() not in NOT_NAMES else names

    def correct(self, chat: Chat, audience: Audience) -> bool:
        """Take the owner's word for who this is. Returns whether it was saved in the contacts."""
        person = chat.person
        person.audience, person.certain = audience, True
        if person.name:
            self.contacts().save(person.name, audience)
        return bool(person.name)

    def decide(self, chat: Chat, decision: Decision, *, text: str = "", reason: str = "") -> None:
        """Save what the owner did with the draft. `text` is their version, for an edit."""
        draft = chat.draft
        final = {Decision.ACCEPT: draft.text, Decision.EDIT: text}.get(decision)
        save_decision(
            self.store, draft, decision, self._names(chat), final_text=final, reason=reason
        )
        chat.person.messages.append(draft.incoming)
        if final:
            chat.turns.append(Turn(speaker=Speaker.OTHER, text=draft.incoming))
            chat.turns.append(Turn(speaker=Speaker.ME, text=final))
        chat.draft = None


def needs_owner(draft: Draft) -> bool:
    """Whether it has a [placeholder] only the owner can fill in, so it can't be accepted as is."""
    return "placeholder" in flags(draft.text)


def prepare_search(store: Store, settings: Settings) -> bool:
    """Index newly approved examples. A problem here only makes drafts less tailored."""
    problem = find_embed_problem(settings)
    try:
        if not problem:
            update_index(store, settings)
    except EmbedError as error:
        problem = error
    if problem:
        _warn_search(problem)
    return not problem


def _warn_search(problem: object) -> None:
    print(f"Can't look for similar examples, so using any that fit. {problem}", file=sys.stderr)
