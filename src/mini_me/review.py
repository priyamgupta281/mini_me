"""The review screen, and forgetting. This is the only place that shows stored messages."""

from collections import Counter
from collections.abc import Collection
from dataclasses import replace

from mini_me.clean import flags, is_unresolved, resolve, tidy
from mini_me.masking import has_secret, mask
from mini_me.store import Store
from mini_me.types import Audience, Origin, Pair, Speaker, Status

AUDIENCES = {"1": Audience.FRIEND, "2": Audience.FAMILY, "3": Audience.WORK}
WARNING = """\
This shows your messages. If this terminal is inside an AI app, stop here and use your Mac's
own Terminal app instead, because the AI may be able to read what's on screen."""
KEYS = """\
Sounds like you?  1 friend   2 family   3 work   (saves it for that audience)
Otherwise:        e edit     x reject   s skip   u undo last   q quit"""
CHOICE_KEYS = """\
It has words like "karunga/karungi":  l keep the left ones   r keep the right ones"""


def review(store: Store, names: Collection[str]) -> None:
    """Go through pending pairs, real ones first. Every decision is saved at once."""
    pending = store.get_pairs(statuses=[Status.PENDING])
    if not pending:
        print("Nothing to review.")
        return
    pending.sort(key=lambda pair: pair.origin is not Origin.REAL)
    print(f"{WARNING}\n")
    input(f"{len(pending)} to review. Press Enter to start, or Ctrl-C to stop. ")

    index, last = 0, None
    while index < len(pending):
        original = pending[index]
        decision = _decide(original, f"{index + 1} of {len(pending)}", names)
        if decision == "quit":
            break
        if decision == "undo":
            if last is None:
                print("Nothing to undo.")
                continue
            index = last
            store.review_pair(pending[index].id, Status.PENDING, my_reply=pending[index].my_reply)
            last = None
            continue
        if isinstance(decision, Pair):
            store.review_pair(
                original.id,
                decision.status,
                audience=decision.audience,
                my_reply=decision.my_reply,
            )
            last = index
        index += 1
    print(summary(store))


def _decide(original: Pair, position: str, names: Collection[str]) -> Pair | str:
    """Ask until there's an answer: the reviewed pair, or "skip", "undo" or "quit"."""
    pair = original
    _show(pair, position)
    while True:
        key = input("> ").strip().lower()
        if key in {"q", "s", "u"}:
            return {"q": "quit", "s": "skip", "u": "undo"}[key]
        if key == "x":
            return replace(original, status=Status.REJECTED)
        if key in AUDIENCES:
            if is_unresolved(pair.my_reply):
                print("Choose l or r first, or e to edit.")
                continue
            changed = pair.my_reply != original.my_reply
            status = Status.REWRITTEN if changed else Status.APPROVED
            return replace(pair, status=status, audience=AUDIENCES[key])
        if key in {"l", "r"} and is_unresolved(pair.my_reply):
            pair = replace(pair, my_reply=resolve(pair.my_reply, 1 if key == "l" else 2))
            _show(pair, position)
        elif key == "e":
            if reply := _edit(names):
                pair = replace(pair, my_reply=reply)
            _show(pair, position)
        else:
            print(KEYS)


def _edit(names: Collection[str]) -> str | None:
    print(
        "Type the reply as you'd send it. Finish with an empty line; empty straight away cancels."
    )
    lines = []
    while line := input("you>  ").strip():
        lines.append(line)
    reply = tidy("\n".join(lines))
    if has_secret(reply):
        print("That looks like it has a password or code in it, so it wasn't kept.")
        return None
    return mask(reply, names) or None


def _show(pair: Pair, position: str) -> None:
    print(f"\n--- {position}, {pair.origin}, conversation {pair.conversation_id} ---")
    for turn in pair.context:
        _print_lines("you" if turn.speaker is Speaker.ME else "them", turn.text)
    _print_lines("them", pair.incoming)
    _print_lines("YOU", pair.my_reply)
    if found := flags(pair.my_reply):
        print(f"Look twice: {', '.join(found)}")
    print(KEYS)
    if is_unresolved(pair.my_reply):
        print(CHOICE_KEYS)


def _print_lines(who: str, text: str) -> None:
    for line in text.splitlines():
        print(f"{who:>4}> {line}")


def summary(store: Store) -> str:
    """Counts by status, and usable examples by audience."""
    pairs = store.get_pairs()
    statuses = Counter(pair.status for pair in pairs)
    usable = Counter(
        pair.audience for pair in pairs if pair.status in (Status.APPROVED, Status.REWRITTEN)
    )
    counts = ", ".join(f"{statuses[status]} {status}" for status in Status)
    ready = ", ".join(f"{usable[audience]} {audience}" for audience in Audience)
    return f"Examples: {counts}.\nReady to use: {ready}."
