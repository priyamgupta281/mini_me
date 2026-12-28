"""The `mini_me chat` command. Nothing typed here is saved."""

import sys

from pydantic_ai.exceptions import AgentRunError

from mini_me.agent import build_agent, is_too_long
from mini_me.config import Settings
from mini_me.doctor import find_chat_problem
from mini_me.model import get_model

try:
    import readline  # noqa: F401  (makes the arrow keys work in input())
except ImportError:
    pass

INTRO = """\
Type a message as if you were a friend writing to you. The agent replies as you.
[need: ...] marks something only you can answer. Nothing is sent or saved.
/new starts over, /exit quits."""


def chat(settings: Settings) -> int:
    if problem := find_chat_problem(settings):
        print(problem, file=sys.stderr)
        return 1
    print(INTRO)
    try:
        _talk(settings)
    except (EOFError, KeyboardInterrupt):  # Ctrl-D, Ctrl-C
        print()
    return 0


def _talk(settings: Settings) -> None:
    agent = build_agent(get_model(settings))
    history, tokens = [], 0
    while True:
        message = input("\nthem> ").strip()
        if message == "/exit":
            return
        if message == "/new":
            history, tokens = [], 0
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
