"""Command line entry point."""

import argparse
import sys

from pydantic import ValidationError

from mini_me.chat import chat
from mini_me.config import CLOUD_WARNING, Settings
from mini_me.doctor import run_checks


def doctor(settings: Settings) -> int:
    healthy = True
    for check in run_checks(settings):
        healthy &= check.ok
        print(f"[{'ok' if check.ok else 'FAIL'}] {check.name}: {check.detail}")
    return 0 if healthy else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mini_me", description="Drafts replies in your voice.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="check the setup").set_defaults(run=doctor)
    commands.add_parser("chat", help="chat with the agent").set_defaults(run=chat)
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
    return args.run(settings)
