"""The `mini_me chat` command. Nothing typed here is saved."""

import sys
from pathlib import Path

from pydantic_ai.exceptions import AgentRunError

from mini_me.agent import build_agent, estimate_tokens, is_too_long
from mini_me.config import Settings
from mini_me.doctor import find_chat_problem
from mini_me.model import get_model
from mini_me.prompt import EXAMPLE, PromptError, load_instructions
from mini_me.types import Audience

try:
    import readline  # noqa: F401  (makes the arrow keys work in input())
except ImportError:
    pass

INTRO = """\
Type a message as if you were someone writing to you. The agent replies as you.
[need: ...] marks something only you can answer. Nothing is sent or saved.
/new starts over, /exit quits."""


def chat(settings: Settings, audience: Audience, sample: bool) -> int:
    if problem := find_chat_problem(settings):
        print(problem, file=sys.stderr)
        return 1
    path, whose = _choose_file(settings, sample)
    try:
        instructions = load_instructions(path)
        prompt = instructions.for_audience(audience)
    except PromptError as error:
        print(f"Problem in {path}: {error}", file=sys.stderr)
        return 1
    print(f"{INTRO}\n\nWriting to: {audience}.")
    print(f"Instructions: {whose}, version {instructions.version}.")
    try:
        _talk(settings, prompt)
    except (EOFError, KeyboardInterrupt):  # Ctrl-D, Ctrl-C
        print()
    return 0


def _choose_file(settings: Settings, sample: bool) -> tuple[Path, str]:
    """Return the instructions file to use, and a few words on whose it is."""
    private = settings.private_dir / "agent.md"
    if sample:
        return EXAMPLE, "the generic example"
    if not private.exists():
        return EXAMPLE, f"the generic example, because there is no {private} yet"
    return private, f"your {private}"


def _talk(settings: Settings, prompt: str) -> None:
    agent = build_agent(get_model(settings), prompt)
    history, tokens = [], estimate_tokens(prompt)
    while True:
        message = input("\nthem> ").strip()
        if message == "/exit":
            return
        if message == "/new":
            history, tokens = [], estimate_tokens(prompt)
            print("Started a new chat.")
            continue
        if not message:
            continue

        if is_too_long(message, tokens, settings.context_length):
            print("Warning: this chat may be too long for the model. Type /new to start over.")
        try:
            result = agent.run_sync(message, message_history=history)
        except AgentRunError:
            # The error itself can quote the message, so it isn't shown.
            reason = find_chat_problem(settings) or "The model gave no usable reply. Try again."
            print(reason, file=sys.stderr)
            continue
        history, tokens = result.all_messages(), result.usage.total_tokens
        print("\n".join(f"you>  {line}" for line in result.output.strip().splitlines()))
