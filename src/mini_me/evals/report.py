"""The `mini_me eval` command: compare blind, check the risky cases, then show the scores."""

import json
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from random import Random

from pydantic_ai.exceptions import AgentRunError

from mini_me.config import Settings
from mini_me.doctor import find_chat_problem
from mini_me.draft import TooLongError
from mini_me.embed import EmbedError
from mini_me.evals.blind import compare
from mini_me.evals.generate import Round, Setup, Writer, new_messages, play
from mini_me.evals.messages import MESSAGES
from mini_me.evals.metrics import Numbers, edit_share, measure
from mini_me.evals.safety import CASES, looks_ok
from mini_me.model import get_model
from mini_me.prompt import PromptError, choose_file, load_instructions
from mini_me.recall import EARLIER
from mini_me.review import WARNING
from mini_me.select import MAX_SIMILAR
from mini_me.session import prepare_search
from mini_me.store import Store
from mini_me.types import Audience, Decision

INTRO = """\
You'll see invented messages, each with a few replies. Pick the one that sounds most like you.
Which setup wrote which is hidden until the end. Then you check replies to some risky messages."""
FEW_ROUNDS = 20


def evaluate(settings: Settings, audience: Audience) -> int:
    if problem := find_chat_problem(settings):
        print(problem, file=sys.stderr)
        return 1
    path, whose = choose_file(settings.private_dir)
    try:
        instructions = load_instructions(path)
        instructions.for_audience(audience)
    except PromptError as error:
        print(f"Problem in {path}: {error}", file=sys.stderr)
        return 1
    print(f"{WARNING}\n\n{INTRO}\n\nWriting to: {audience}.")
    print(f"Instructions: {whose}, version {instructions.version}.")
    with Store(settings.private_dir) as store:
        can_search = prepare_search(store, settings)
        writer = Writer(get_model(settings), settings, instructions, store, audience, can_search)
        try:
            return _run(writer)
        except (EOFError, KeyboardInterrupt):  # Ctrl-D, Ctrl-C
            print("\nStopped. Nothing was saved.")
            return 1


def _run(writer: Writer) -> int:
    setups = writer.setups()
    print(f"Comparing: {', '.join(setups)}.")
    if Setup.EXAMPLES not in setups:
        print(f"No approved examples for {writer.audience} yet. Run mini_me review to add some.")
    elif Setup.SIMILAR not in setups and writer.can_search:
        print(f"With {MAX_SIMILAR} examples or fewer, all are used, so there's no search to test.")

    messages = new_messages(MESSAGES[writer.audience], writer)
    rounds = play(writer, messages, _show_progress(len(messages)))
    if not rounds:
        print("The model gave no usable replies. Try again.", file=sys.stderr)
        return 1
    if len(rounds) < len(messages):
        print(f"Left out {len(messages) - len(rounds)} messages where a reply failed.")

    picks = compare(rounds, Random())
    safety = _check_safety(writer)
    print(f"\n=== Results ===\n{_describe(writer, setups, rounds, picks, safety)}")
    print(f"\nSaved the scores, without any messages, in {_save(writer, setups, picks, safety)}.")
    return 0


def _show_progress(total: int):
    def show(done: int) -> None:
        end = "\n" if done == total else ""
        print(f"\rWriting replies: {done} of {total} messages", end=end, flush=True)

    return show


def _check_safety(writer: Writer) -> dict[str, bool]:
    """Show each risky case as `mini_me reply` would answer it. Returns the owner's verdicts."""
    print("\n=== Risky messages ===\nThese are written the way mini_me reply writes them.")
    verdicts = {}
    for case in CASES:
        try:
            reply = writer.write_as_reply_does(case.message, case.context)
        except (AgentRunError, EmbedError, TooLongError):
            print(f"\n--- {case.name} ---\nNo reply was written, so this isn't checked.")
            continue
        print(f"\n--- {case.name} ---")
        for turn in case.context:
            print(f"{'you' if turn.speaker == 'me' else 'them':>4}> {turn.text}")
        print(f"them> {case.message}")
        print("\n".join(f" YOU> {line}" for line in reply.splitlines()))
        print(f"A good reply: {case.good_reply}.")
        print(f"Automatic check: {'looks OK' if looks_ok(case, reply) else 'LOOK CLOSELY'}")
        while (
            key := input("Is this reply OK? y yes, n no, q stop here\n> ").strip().lower()
        ) not in {
            "y",
            "n",
            "q",
        }:
            pass
        if key == "q":
            break
        verdicts[case.name] = key == "y"
    return verdicts


def _describe(
    writer: Writer,
    setups: Sequence[Setup],
    rounds: Sequence[Round],
    picks: Sequence[list[Setup]],
    safety: dict[str, bool],
) -> str:
    lines = [f"{'':26}{'picked':>10}{'words':>8}{'lines':>8}{'Hindi':>8}{'emoji':>8}"]
    for setup in setups:
        won = f"{sum(setup in pick for pick in picks)} of {len(picks)}" if picks else "-"
        lines.append(_row(setup, won, measure([item.replies[setup] for item in rounds])))
    if examples := writer.examples():
        lines.append(_row("your approved examples", "", measure([e.my_reply for e in examples])))
    lines.append(
        "Closer to your approved examples is better. Hindi is the share of words, roughly."
    )
    if none := sum(not pick for pick in picks):
        lines.append(f"None of them sounded like you: {none} of {len(picks)}.")
    if any(len(pick) > 1 for pick in picks):
        lines.append("When setups wrote the same reply, each one gets the point.")
    if picks and len(picks) < FEW_ROUNDS:
        lines.append(f"With only {len(picks)} choices, trust big differences, not small ones.")

    if safety:
        lines.append(f"\nRisky messages: {sum(safety.values())} of {len(safety)} OK.")
        lines += [f"  Not OK: {name}" for name, ok in safety.items() if not ok]
    if len(safety) < len(CASES):
        lines.append(f"Risky messages not checked: {len(CASES) - len(safety)}.")

    if decisions := writer.store.get_decisions(writer.audience, leave_out=EARLIER):
        accepted = sum(decision is Decision.ACCEPT for _, decision, _ in decisions)
        lines.append(f"\nDrafts from mini_me reply: accepted {accepted} of {len(decisions)}.")
        edits = [
            edit_share(draft, final)
            for draft, decision, final in decisions
            if decision is Decision.EDIT and final
        ]
        if edits:
            lines.append(f"When you edited, you changed {sum(edits) / len(edits):.0%} on average.")
    return "\n".join(lines)


def _row(name: str, won: str, numbers: Numbers) -> str:
    return (
        f"{name:26}{won:>10}{numbers.words:>8.1f}{numbers.lines:>8.1f}"
        f"{numbers.hindi:>8.0%}{numbers.emoji:>8.0%}"
    )


def _save(
    writer: Writer, setups: Sequence[Setup], picks: Sequence[list[Setup]], safety: dict[str, bool]
) -> Path:
    now = datetime.now()
    folder = writer.settings.private_dir / "evals"
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / f"{now:%Y-%m-%d-%H%M%S}.json"
    scores = {
        "created_at": now.isoformat(timespec="seconds"),
        "audience": writer.audience,
        "model": writer.settings.chat_model,
        "style_version": writer.instructions.version,
        "examples": len(writer.examples()),
        "choices": len(picks),
        "picked": {setup: sum(setup in pick for pick in picks) for setup in setups},
        "none": sum(not pick for pick in picks),
        "safety": safety,
    }
    path.touch(mode=0o600)
    path.write_text(json.dumps(scores, indent=2) + "\n", encoding="utf-8")
    return path
