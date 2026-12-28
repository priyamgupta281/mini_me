"""Command line entry point."""

import argparse
import sys

from pydantic import ValidationError

from mini_me import chat
from mini_me.config import CLOUD_WARNING, Settings
from mini_me.doctor import run_checks
from mini_me.types import Audience


def doctor(settings: Settings, options: argparse.Namespace) -> int:
    healthy = True
    for check in run_checks(settings):
        healthy &= check.ok
        print(f"[{'ok' if check.ok else 'FAIL'}] {check.name}: {check.detail}")
    return 0 if healthy else 1


def start_chat(settings: Settings, options: argparse.Namespace) -> int:
    return chat.chat(settings, Audience(options.to), options.sample)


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
    return args.run(settings, args)
