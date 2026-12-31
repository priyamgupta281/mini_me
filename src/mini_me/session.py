"""Drafting replies, one chat at a time. The terminal and the web page both use this."""

import sys
from dataclasses import dataclass, field, replace

from pydantic_ai.exceptions import AgentRunError

from mini_me.clean import flags
from mini_me.config import Settings
from mini_me.doctor import find_chat_problem, find_embed_problem
from mini_me.draft import make_draft
from mini_me.embed import EmbedError
from mini_me.feedback import save_decision
from mini_me.learn import learn
from mini_me.listen import transcribe
from mini_me.model import get_model
from mini_me.prompt import PromptError, choose_file, load_instructions
from mini_me.recall import as_draft, find_earlier, fingerprint
from mini_me.retrieve import find_similar, update_index
from mini_me.store import Store
from mini_me.types import Audience, Decision, Draft, Speaker, Turn


class SetupError(Exception):
    """Drafting can't start. The message says what to do, and is safe to show."""


@dataclass
class Chat:
    audience: Audience
    turns: list[Turn] = field(default_factory=list)  # what was really said, oldest first
    draft: Draft | None = None  # waiting for a decision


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

    def write(self, chat: Chat, message: str, note: str = "") -> Draft:
        """Draft a reply to a new message, or write it again after a correction.

        `note` is what to say, in the owner's few words. It isn't saved.
        """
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
            chat.audience,
            message,
            chat.turns,
            similarity,
            note,
        )
        if not note:  # the owner is answering now, so an older answer isn't needed
            draft = self._recall(draft)
        chat.draft = replace(draft, question=fingerprint(message))
        return chat.draft

    def listen(self, recording: bytes) -> str:
        """Write down what was said. Neither the sound nor the words are saved."""
        return transcribe(self.model, self.instructions, recording)

    def _recall(self, draft: Draft) -> Draft:
        """Swap a draft that only asks the owner for their earlier answer, if there is one."""
        if not needs_owner(draft):
            return draft
        try:
            answer = find_earlier(
                self.store.get_answers(draft.audience),
                self.settings,
                self.model,
                self.instructions,
                draft.incoming,
                self.can_search,
            )
        except (EmbedError, AgentRunError):  # asking again is always safe
            print("Couldn't look for an earlier answer.", file=sys.stderr)
            return draft
        return as_draft(draft, answer) if answer else draft

    def decide(self, chat: Chat, decision: Decision, *, text: str = "", reason: str = "") -> None:
        """Save what the owner did with the draft, and learn from what they'll send.

        `text` is their version, for an edit.
        """
        draft = chat.draft
        if draft is None:
            raise ValueError("There's no draft to decide on")
        final = {Decision.ACCEPT: draft.text, Decision.EDIT: text}.get(decision)
        saved = save_decision(self.store, draft, decision, final_text=final, reason=reason)
        if final:
            if learn(self.store, draft, final, saved) and self.can_search:
                prepare_search(self.store, self.settings)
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
        problem = str(error)
    if problem:
        _warn_search(problem)
    return not problem


def _warn_search(problem: object) -> None:
    print(f"Can't look for similar examples, so using any that fit. {problem}", file=sys.stderr)
