"""Command line entry point."""

import argparse
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from mini_me import chat
from mini_me.config import CLOUD_WARNING, Settings
from mini_me.doctor import run_checks
from mini_me.importers import import_file
from mini_me.masking import load_names
from mini_me.review import review, summary
from mini_me.store import Store
from mini_me.types import Audience


def doctor(settings: Settings, options: argparse.Namespace) -> int:
    healthy = True
    for check in run_checks(settings):
        healthy &= check.ok
        print(f"[{'ok' if check.ok else 'FAIL'}] {check.name}: {check.detail}")
    return 0 if healthy else 1


def start_chat(settings: Settings, options: argparse.Namespace) -> int:
    return chat.chat(settings, Audience(options.to), options.sample)


def import_examples(settings: Settings, options: argparse.Namespace) -> int:
    """Prints counts only."""
    names = load_names(settings.private_dir)
    try:
        with Store(settings.private_dir) as store:
            report = import_file(store, options.file, names)
            totals = summary(store)
    except (OSError, UnicodeDecodeError):
        print(f"Can't read {options.file} as a text file.", file=sys.stderr)
        return 1
    print(f"Read {report.conversations} conversations.")
    print(
        f"Added {report.real + report.invented} examples: "
        f"{report.real} real, {report.invented} invented."
    )
    for reason, count in sorted(report.skipped.items()):
        print(f"Skipped {count} {reason}")
    print(f"Names being hidden: {len(names)}")
    print(totals)
    return 0


def start_review(settings: Settings, options: argparse.Namespace) -> int:
    with Store(settings.private_dir) as store:
        try:
            review(store, load_names(settings.private_dir))
        except (EOFError, KeyboardInterrupt):  # decisions are already saved
            print(f"\n{summary(store)}")
    return 0


def forget(settings: Settings, options: argparse.Namespace) -> int:
    chosen = {"source": options.source, "conversation_id": options.conversation}
    chosen = {name: value for name, value in chosen.items() if value is not None}
    with Store(settings.private_dir) as store:
        pairs = store.get_pairs()
        if not pairs:
            print("Nothing is stored.")
            return 0
        if not chosen:
            for source, count in Counter(pair.source for pair in pairs).items():
                print(f"{source}: {count} examples")
            print("Choose what to delete with --source FILE, --conversation ID, or both.")
            return 0
        count = sum(
            all(getattr(pair, name) == value for name, value in chosen.items()) for pair in pairs
        )
        if not count:
            print("Nothing matches, so nothing was deleted.")
            return 1
        print(f"This deletes {count} examples and your reviews of them. It can't be undone.")
        try:
            answer = input("Type yes to delete: ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
            print()
        if answer.strip().lower() != "yes":
            print("Nothing was deleted.")
            return 1
        print(f"Deleted {store.delete_pairs(**chosen)}. The original file is untouched.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mini_me", description="Drafts replies in your voice.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="check the setup").set_defaults(run=doctor)
    chatting = commands.add_parser("chat", help="chat with the agent")
    chatting.add_argument(
        "--to", choices=list(Audience), default=Audience.FRIEND, help="who you're writing to"
    )
    chatting.add_argument(
        "--sample",
        action="store_true",
        help="ignore your own instructions and use the generic example",
    )
    chatting.set_defaults(run=start_chat)
    importing = commands.add_parser("import", help="import example conversations")
    importing.add_argument("file", type=Path, help="a .txt or .jsonl file of JSON records")
    importing.set_defaults(run=import_examples)
    commands.add_parser("review", help="approve, rewrite or reject examples").set_defaults(
        run=start_review
    )
    forgetting = commands.add_parser("forget", help="delete imported examples")
    forgetting.add_argument("--source", metavar="FILE", help="everything from this file")
    forgetting.add_argument("--conversation", metavar="ID", help="one conversation")
    forgetting.set_defaults(run=forget)
    args = parser.parse_args(argv)

    try:
        settings = Settings()
    except ValidationError as error:
        for problem in error.errors():
            name = "".join(f"{part}: " for part in problem["loc"]).upper()
            print(f"Settings problem: {name}{problem['msg']}", file=sys.stderr)
        return 2
    if settings.allow_cloud:
        print(CLOUD_WARNING, file=sys.stderr)
    try:
        return args.run(settings, args)
    except (sqlite3.Error, RuntimeError) as error:
        print(f"Database problem: {error}", file=sys.stderr)
        return 1
