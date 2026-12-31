"""The `mini_me reply` command: paste a message, get a draft, decide. It never sends anything."""

import sys

from pydantic_ai.exceptions import AgentRunError

from mini_me.clean import flags, tidy
from mini_me.config import Settings
from mini_me.doctor import find_chat_problem
from mini_me.draft import TooLongError
from mini_me.identify import ask_audience, read_change
from mini_me.review import WARNING
from mini_me.session import Chat, Desk, SetupError, needs_owner
from mini_me.types import Audience, Decision

try:
    import termios
except ImportError:  # not on Windows
    termios = None  # type: ignore[assignment]

INTRO = """\
Paste a message you received, then press Enter on an empty line. You get a draft to accept, edit
or reject. Your decision is saved on this computer. Nothing is sent: you copy the reply yourself.
/new starts a new chat, /to family (or friend, work) corrects who it's for, /exit quits."""
KEYS = """\
a accept   n note   e edit   x reject   q quit without saving this one
/to friend, /to family or /to work writes it again for them
n takes a few words, such as "kal subah", and writes the reply from them"""


def reply(settings: Settings, audience: Audience | None) -> int:
    """Without an audience, it asks at the start of each chat."""
    try:
        desk = Desk(settings, audience)
    except SetupError as error:
        print(error, file=sys.stderr)
        return 1
    with desk:
        print(f"{WARNING}\n\n{INTRO}\n")
        print(f"Instructions: {desk.whose}, version {desk.instructions.version}.")
        try:
            _talk(desk, audience)
        except (EOFError, KeyboardInterrupt):  # Ctrl-D, Ctrl-C
            print()
    return 0


def _talk(desk: Desk, audience: Audience | None) -> None:
    chat = _start(audience)
    while (incoming := _read("them> ")) != "/exit":
        if incoming == "/new":
            print("Started a new chat.")
            chat = _start(audience)
        elif change := read_change(incoming):
            _set_audience(chat, change)
        elif incoming:
            try:
                _answer(desk, chat, incoming)
            except TooLongError:
                print("That message is too long for the model. Try a shorter part of it.")
            except AgentRunError:
                # The error itself can quote the message, so it isn't shown.
                reason = find_chat_problem(desk.settings)
                print(reason or "The model gave no usable reply. Try again.", file=sys.stderr)


def _start(audience: Audience | None) -> Chat:
    chat = Chat(audience or ask_audience())
    print(f"Writing to: {chat.audience}.")
    return chat


def _set_audience(chat: Chat, audience: Audience) -> None:
    chat.audience = audience
    print(f"Writing to: {audience}.")


def _answer(desk: Desk, chat: Chat, incoming: str) -> None:
    """Draft, and draft again for as long as the owner corrects who it's for or adds a note."""
    note = ""
    while True:
        draft = desk.write(chat, incoming, note)
        used = len(draft.example_ids)
        if draft.answered_at:
            day = f"{draft.answered_at.astimezone():%d %B %Y}"
            print(f"\n--- you answered this before, on {day}. Is it still true? ---")
        else:
            print(f"\n--- draft for {draft.audience}, using {used} of your examples ---")
        print(f"{draft.text}\n---")
        if found := flags(draft.text):
            print(f"Look twice: {', '.join(found)}")
        print(KEYS)
        _drop_leftover_input()
        change = _decide(desk, chat)
        if not change:
            return
        if isinstance(change, Audience):
            _set_audience(chat, change)
        else:
            note = change


def _decide(desk: Desk, chat: Chat) -> Audience | str | None:
    """Ask until there's a decision, and save it. Or return who to write it for, or a note."""
    while True:
        key = input("> ").strip().lower()
        if change := read_change(key):
            return change
        if key == "a":
            if chat.draft and needs_owner(chat.draft):
                print("Only you can fill in the [brackets]. Press n for a note, or e to write it.")
                continue
            desk.decide(chat, Decision.ACCEPT)
            print("Saved. Copy the draft and send it yourself.")
        elif key == "n":
            if note := input("What do you want to say? ").strip():
                return note
            print(KEYS)
            continue
        elif key == "e":
            print(
                "Type the reply as you'd send it, then an empty line. Empty straight away cancels."
            )
            if not (final := _read("you>  ")):
                print(KEYS)
                continue
            desk.decide(chat, Decision.EDIT, text=final)
            print("Saved. Copy your version and send it yourself.")
        elif key == "x":
            reason = input("Why? (optional, press Enter to skip) ").strip()
            desk.decide(chat, Decision.REJECT, reason=reason)
            print("Saved as rejected.")
            return None
        elif key == "q":
            raise EOFError
        else:
            print(KEYS)
            continue
        print("Next message in this chat, or /new for someone else.")
        return None


def _read(prompt: str) -> str:
    """Read lines up to an empty one. A command such as /new needs no empty line."""
    lines = []
    while line := input(prompt).strip():
        lines.append(line)
        if lines in (["/new"], ["/exit"]) or (len(lines) == 1 and read_change(line)):
            break
    return tidy("\n".join(lines))


def _drop_leftover_input() -> None:
    """Forget what was typed while waiting, so the end of a long paste can't pick a decision."""
    if termios and sys.stdin.isatty():
        termios.tcflush(sys.stdin, termios.TCIFLUSH)
