"""Builds the agent's prompt from one Markdown file. No prompt text lives in the code."""

import hashlib
import re
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

from mini_me.types import Audience

EXAMPLE = Path(__file__).parents[2] / "examples" / "agent.md"  # generic, safe to publish

RULES = "rules"
EVERYONE = "everyone"
SECTIONS = (RULES, EVERYONE, *Audience)
STYLE_MARK = "{style}"  # where the style sections go in the rules
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
UNFILLED = re.compile(r"\s*[-*] [^:]+:\s*")


class PromptError(Exception):
    """The file can't be used. Messages give line numbers, never the file's text."""


@dataclass(frozen=True)
class Instructions:
    sections: dict[str, str] = field(repr=False)
    version: str  # changes whenever what the model sees changes

    def for_audience(self, audience: Audience) -> str:
        """The whole prompt: the rules, with the style for this audience in place."""
        names = (EVERYONE, audience)
        style = [f"{name.title()}:\n{self.sections[name]}" for name in names if self.sections[name]]
        if not style:
            raise PromptError(f"Nothing is filled in under Everyone or {audience.title()}")
        return self.sections[RULES].replace(STYLE_MARK, "\n\n".join(style))


def load_instructions(path: Path) -> Instructions:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise PromptError(f"Can't read {path} as a text file") from None

    lines = _split(text)
    sections = {name: _filled(lines[name]) for name in SECTIONS}
    sections[RULES] = "\n".join(lines[RULES]).strip()
    if sections[RULES].count(STYLE_MARK) != 1:
        raise PromptError(f"The Rules section must contain {STYLE_MARK} exactly once")
    content = "\0".join(sections[name] for name in SECTIONS)
    return Instructions(sections, hashlib.sha256(content.encode()).hexdigest()[:12])


def _split(text: str) -> dict[str, list[str]]:
    # Keep each comment's line breaks, so line numbers in errors stay right.
    text = COMMENT.sub(lambda comment: "\n" * comment[0].count("\n"), text)
    sections: dict[str, list[str]] = {name: [] for name in SECTIONS}
    seen, current = set(), None
    for number, line in enumerate(text.splitlines(), start=1):
        if "<!--" in line:
            raise PromptError(f"Line {number}: this comment is never closed with -->")
        if line.startswith("## "):
            current = line[3:].strip().lower()
            if current not in SECTIONS:
                raise PromptError(
                    f"Line {number}: use only the headings Rules, Everyone, Friend, Family and Work"
                )
            if current in seen:
                raise PromptError(f"Line {number}: this heading appears twice")
            seen.add(current)
        elif current:
            sections[current].append(line.rstrip())
        elif line.strip() and not line.startswith("# "):
            raise PromptError(f"Line {number}: move this text under one of the ## headings")
    return sections


def _filled(lines: list[str]) -> str:
    """Drop blank lines, and prompts such as "- Emoji:" with nothing written for them."""
    lines = [line for line in lines if line.strip()]
    kept = []
    for line, following in pairwise([*lines, ""]):
        has_bullets_under_it = _indent(following) > _indent(line)
        if has_bullets_under_it or not UNFILLED.fullmatch(line):
            kept.append(line)
    return "\n".join(kept)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())
