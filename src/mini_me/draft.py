"""Makes one draft: the owner's style and approved examples, the conversation, then the model."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import ModelMessage, ModelRequest, ModelResponse, TextPart, UserPromptPart
from pydantic_ai.models import Model

from mini_me.agent import MAX_REPLY_TOKENS, build_agent, estimate_tokens
from mini_me.clean import tidy
from mini_me.config import Settings
from mini_me.prompt import Instructions
from mini_me.select import as_text, pick_examples
from mini_me.store import Store
from mini_me.types import Audience, Draft, Speaker, Turn

MAX_CONTEXT = 10  # earlier turns


class TooLongError(Exception):
    """The message can't fit in the model's context, so it would be cut off silently."""


def make_draft(
    model: Model,
    settings: Settings,
    instructions: Instructions,
    store: Store,
    audience: Audience,
    incoming: str,
    context: Sequence[Turn] = (),
    similarity: Mapping[int, float] | None = None,
    note: str = "",
) -> Draft:
    """Write a draft. Earlier turns are dropped before the message, and examples before those."""
    # `note` is what the owner wants to say, in a few words.
    # `similarity` scores stored pairs against this message; without it, all that fit are used.
    # The wording around the examples is counted even if there turn out to be none.
    build_prompt = instructions.for_note if note else instructions.for_audience
    # One line, so the message can't pass off its own text as the note.
    request = f"Message: {incoming}\nNote: {' '.join(note.split())}" if note else incoming
    fixed = build_prompt(audience, " ") + request
    room = settings.context_length - MAX_REPLY_TOKENS - estimate_tokens(fixed)
    if room < 0:
        raise TooLongError
    context = tuple(context[-MAX_CONTEXT:])
    while context and _size(context) > room:
        context = context[1:]

    examples = pick_examples(store, audience, room - _size(context), similarity)
    prompt = build_prompt(audience, "\n\n".join(map(as_text, examples)))
    result = build_agent(model, prompt).run_sync(request, message_history=_history(context))
    text = tidy(result.output)
    if not text:
        raise UnexpectedModelBehavior("Empty reply")
    return Draft(
        incoming=incoming,
        text=text,
        model=settings.chat_model,
        style_version=instructions.version,
        audience=audience,
        created_at=datetime.now(UTC),
        context=context,
        example_ids=tuple(example.pair.saved_id for example in examples),
        from_note=bool(note),
    )


def _size(context: Sequence[Turn]) -> int:
    return sum(estimate_tokens(turn.text) for turn in context)


def _history(context: Sequence[Turn]) -> list[ModelMessage]:
    return [
        ModelResponse(parts=[TextPart(turn.text)])
        if turn.speaker is Speaker.ME
        else ModelRequest(parts=[UserPromptPart(turn.text)])
        for turn in context
    ]
