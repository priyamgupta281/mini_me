"""Command line entry point."""

import argparse
import sqlite3
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from pydantic import ValidationError

from mini_me import chat, notes
from mini_me.config import CLOUD_WARNING, Settings
from mini_me.doctor import find_embed_problem, run_checks
from mini_me.embed import EmbedError
from mini_me.evals import auto
from mini_me.evals.report import evaluate
from mini_me.history import History
from mini_me.importers import import_file
from mini_me.learn import LEARNED
from mini_me.prompt import EXAMPLE
from mini_me.reply import reply
from mini_me.retrieve import update_index
from mini_me.review import review, summary
from mini_me.store import Store
from mini_me.types import Audience
from mini_me.ui import server


def doctor(settings: Settings, options: argparse.Namespace) -> int:
    healthy = True
    for check in run_checks(settings):
        healthy &= check.ok
        print(f"[{'ok' if check.ok else 'FAIL'}] {check.name}: {check.detail}")
    return 0 if healthy else 1


def init(settings: Settings, options: argparse.Namespace) -> int:
    path = settings.private_dir / "agent.md"
    settings.private_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as file:
            path.chmod(0o600)
            file.write(EXAMPLE.read_text(encoding="utf-8"))
    except FileExistsError:
        print(f"You already have {path}. It wasn't changed.")
        return 0
    print(f"Made {path}. Fill in Everyone, Friend and Work to make it sound like you.")
    return 0


def start_chat(settings: Settings, options: argparse.Namespace) -> int:
    return chat.chat(settings, options.to and Audience(options.to), options.sample)


def import_examples(settings: Settings, options: argparse.Namespace) -> int:
    """Prints counts only."""
    try:
        with Store(settings.private_dir) as store:
            report = import_file(store, options.file)
            totals = summary(store)
    except FileNotFoundError:
        print(f"There is no file called {options.file}.", file=sys.stderr)
        return 1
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
    print(totals)
    return 0


def start_review(settings: Settings, options: argparse.Namespace) -> int:
    with Store(settings.private_dir) as store:
        try:
            review(store)
        except (EOFError, KeyboardInterrupt):  # decisions are already saved
            print(f"\n{summary(store)}")
    return 0


def index(settings: Settings, options: argparse.Namespace) -> int:
    """Prints counts only."""
    if problem := find_embed_problem(settings):
        print(problem, file=sys.stderr)
        return 1
    with Store(settings.private_dir) as store:
        try:
            new = update_index(store, settings)
        except EmbedError as error:
            print(error, file=sys.stderr)
            return 1
        print(f"Indexed {new} new examples.\n{summary(store)}")
    return 0


def start_reply(settings: Settings, options: argparse.Namespace) -> int:
    return reply(settings, options.to and Audience(options.to))


def forget_assistant(settings: Settings) -> int:
    with History(settings.private_dir) as history:
        if not (count := len(history.get_chats())):
            print("No chats with the assistant are stored.")
            return 1
        print(f"This deletes all {count} chats with the assistant. It can't be undone.")
        if not _confirm():
            return 1
        print(f"Deleted {history.delete()}. Its notes stay in {settings.private_dir / notes.FILE}.")
    return 0


def forget(settings: Settings, options: argparse.Namespace) -> int:
    if options.assistant:
        return forget_assistant(settings)
    with History(settings.private_dir) as history:
        chats = len(history.get_chats())
    chosen = {"source": options.source, "conversation_id": options.conversation}
    chosen = {name: value for name, value in chosen.items() if value is not None}
    with Store(settings.private_dir) as store:
        pairs, drafts = store.get_pairs(), store.count_drafts()
        learned = sum(pair.source == LEARNED for pair in pairs)
        if options.learned:
            chosen = {"source": LEARNED}
        if options.drafts:
            if not drafts and not learned:
                print("No drafts are stored.")
                return 1
            print(f"This deletes all {drafts} drafts, your decisions, and the {learned} examples")
            print("learned from them. It can't be undone.")
            if not _confirm():
                return 1
            store.delete_pairs(source=LEARNED)
            print(f"Deleted {store.delete_drafts()}.")
            return 0
        if not pairs and not drafts and not chats:
            print("Nothing is stored.")
            return 0
        if not chosen:
            for source, count in Counter(pair.source for pair in pairs).items():
                print(f"{source}: {count} examples")
            print(f"Drafts from mini_me reply: {drafts}")
            print(f"Chats with the assistant: {chats}")
            print("Delete examples with --source FILE, --conversation ID or both.")
            print("Delete what it learned from your replies with --learned.")
            print("Delete all drafts, and what it learned from them, with --drafts.")
            print("Delete all chats with the assistant with --assistant.")
            return 0
        count = sum(
            all(getattr(pair, name) == value for name, value in chosen.items()) for pair in pairs
        )
        if not count:
            print("Nothing matches, so nothing was deleted.")
            return 1
        print(f"This deletes {count} examples and your reviews of them. It can't be undone.")
        if not _confirm():
            return 1
        print(f"Deleted {store.delete_pairs(**chosen)}. Files you imported are untouched.")
    return 0


def start_ui(settings: Settings, options: argparse.Namespace) -> int:
    return server.run(settings, browser=not options.no_browser)


def start_eval(settings: Settings, options: argparse.Namespace) -> int:
    if options.auto:
        return auto.evaluate(settings, options.auto)
    return evaluate(settings, Audience(options.to))


def _confirm() -> bool:
    try:
        answer = input("Type yes to delete: ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
        print()
    if answer.strip().lower() == "yes":
        return True
    print("Nothing was deleted.")
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mini_me", description="Drafts replies in your voice.")
    parser.add_argument("--version", action="version", version=f"mini_me {version('mini_me')}")
    parser.set_defaults(run=start_ui, no_browser=False)
    commands = parser.add_subparsers(
        dest="command", description="With no command, it opens the UI."
    )
    opening = commands.add_parser("ui", help="open the chat page (the same as no command)")
    opening.add_argument("--no-browser", action="store_true", help="only print its address")
    opening.set_defaults(run=start_ui)
    commands.add_parser("doctor", help="check the setup").set_defaults(run=doctor)
    commands.add_parser("init", help="copy the generic instructions, to make yours").set_defaults(
        run=init
    )
    chatting = commands.add_parser("chat", help="chat with the agent")
    chatting.add_argument(
        "--to", choices=list(Audience), help="skip the question, and use this for every chat"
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
    commands.add_parser("index", help="prepare approved examples for searching").set_defaults(
        run=index
    )
    replying = commands.add_parser("reply", help="draft a reply to a message you received")
    replying.add_argument(
        "--to", choices=list(Audience), help="skip the question, and use this for every chat"
    )
    replying.set_defaults(run=start_reply)
    evaluating = commands.add_parser("eval", help="see which setup sounds most like you")
    evaluating.add_argument(
        "--to", choices=list(Audience), default=Audience.FRIEND, help="who you're writing to"
    )
    evaluating.add_argument(
        "--auto",
        nargs="?",
        const="all",
        choices=["all", "strict", "rest", *auto.PARTS],
        help="checks that score themselves: all, the strict ones (no failures), the rest, or half "
        "of either",
    )
    evaluating.set_defaults(run=start_eval)
    forgetting = commands.add_parser("forget", help="delete imported examples or saved drafts")
    drafts_or_source = forgetting.add_mutually_exclusive_group()
    drafts_or_source.add_argument("--drafts", action="store_true", help="every saved draft")
    drafts_or_source.add_argument(
        "--learned", action="store_true", help="examples learned from your replies"
    )
    drafts_or_source.add_argument(
        "--assistant", action="store_true", help="every chat with the assistant"
    )
    drafts_or_source.add_argument("--source", metavar="FILE", help="everything from this file")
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
