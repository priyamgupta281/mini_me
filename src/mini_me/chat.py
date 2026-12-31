"""The `mini_me chat` command. Nothing typed here is saved."""

import sys

from pydantic_ai.exceptions import AgentRunError
from pydantic_ai.messages import ModelMessage

from mini_me.agent import build_agent, estimate_tokens, is_too_long
from mini_me.config import Settings
from mini_me.doctor import find_chat_problem
from mini_me.identify import ask_audience, read_change
from mini_me.model import get_model
from mini_me.prompt import Instructions, PromptError, choose_file, load_instructions
from mini_me.types import Audience

try:
    import readline  # noqa: F401  (makes the arrow keys work in input())
except ImportError:
    pass

INTRO = """\
Type a message as if you were someone writing to you. The agent replies as you.
[need: ...] marks something only you can answer. Nothing is sent or saved.
/new starts over, /to family (or friend, work) changes who you are, /exit quits."""


def chat(settings: Settings, audience: Audience | None, sample: bool) -> int:
    """Without an audience, it asks at the start of each chat."""
    if problem := find_chat_problem(settings):
        print(problem, file=sys.stderr)
        return 1
    path, whose = choose_file(settings.private_dir, sample)
    try:
        instructions = load_instructions(path)
        for possible in [audience] if audience else Audience:
            instructions.for_audience(possible)  # fail now, not after a message
    except PromptError as error:
        print(f"Problem in {path}: {error}", file=sys.stderr)
        return 1
    print(f"{INTRO}\n")
    print(f"Instructions: {whose}, version {instructions.version}.")
    try:
        _talk(settings, instructions, audience)
    except (EOFError, KeyboardInterrupt):  # Ctrl-D, Ctrl-C
        print()
    return 0


def _talk(settings: Settings, instructions: Instructions, always: Audience | None) -> None:
    model = get_model(settings)
    history: list[ModelMessage] = []
    used = 0
    audience = always or ask_audience()
    print(f"Writing to: {audience}.")
    while True:
        message = input("\nthem> ").strip()
        if message == "/exit":
            return
        if message == "/new":
            history, used = [], 0
            print("Started a new chat.")
            audience = always or ask_audience()
            print(f"Writing to: {audience}.")
            continue
        if change := read_change(message):
            audience = change
            print(f"Writing to: {change}.")
            continue
        if not message:
            continue

        prompt = instructions.for_audience(audience)
        if is_too_long(message, used or estimate_tokens(prompt), settings.context_length):
            print("Warning: this chat may be too long for the model. Type /new to start over.")
        try:
            result = build_agent(model, prompt).run_sync(message, message_history=history)
        except AgentRunError:
            # The error itself can quote the message, so it isn't shown.
            reason = find_chat_problem(settings) or "The model gave no usable reply. Try again."
            print(reason, file=sys.stderr)
            continue
        history, used = result.all_messages(), result.usage.total_tokens
        print("\n".join(f"you>  {line}" for line in result.output.strip().splitlines()))
