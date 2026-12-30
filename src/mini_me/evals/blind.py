"""The blind comparison: pick the reply that sounds most like you, without seeing who wrote it."""

from collections.abc import Sequence
from random import Random

from mini_me.evals.generate import Round, Setup


def shuffled(this_round: Round, random: Random) -> list[tuple[str, list[Setup]]]:
    """The different replies in random order. Setups that wrote the same reply share one entry."""
    authors: dict[str, list[Setup]] = {}
    for setup, reply in this_round.replies.items():
        authors.setdefault(reply, []).append(setup)
    options = list(authors.items())
    random.shuffle(options)
    return options


def compare(rounds: Sequence[Round], random: Random) -> list[list[Setup]]:
    """Ask for each round. Returns who wrote each pick, empty for "none of them"."""
    rounds = random.sample(rounds, len(rounds))
    picks = []
    for number, this_round in enumerate(rounds, start=1):
        options = shuffled(this_round, random)
        if len(options) == 1:
            continue  # they all wrote the same thing, so there's nothing to choose
        print(f"\n--- {number} of {len(rounds)} ---\nthem> {this_round.message}\n")
        for key, (reply, _) in enumerate(options, start=1):
            print("\n".join(f"  {key} | {line}" for line in reply.splitlines()) + "\n")
        answer = _ask(len(options))
        if answer is None:
            break
        picks.append(options[answer - 1][1] if answer else [])
    return picks


def _ask(count: int) -> int | None:
    keys = f"1 to {count}, 0 none of them, q stop here"
    print(f"Which sounds most like you?  {keys}")
    while True:
        key = input("> ").strip().lower()
        if key == "q":
            return None
        if key in {str(number) for number in range(count + 1)}:
            return int(key)
        print(keys)
