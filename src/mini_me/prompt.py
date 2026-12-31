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
EXAMPLES = "examples"
NOTE = "note"
VOICE = "voice"
ROMAN = "roman"
SAME = "same"
SECTIONS = (RULES, EVERYONE, *Audience, EXAMPLES, NOTE, VOICE, ROMAN, SAME)
UNUSED = "guess"  # older copies still have this section, so it's allowed but ignored
STYLE_MARK = "{style}"  # where the style sections go in the rules
EXAMPLES_MARK = "{examples}"  # where the approved examples go in the Examples section
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
UNFILLED = re.compile(r"\s*[-*] [^:]+:\s*")


class PromptError(Exception):
    """The file can't be used. Messages give line numbers, never the file's text."""


@dataclass(frozen=True)
class Instructions:
    sections: dict[str, str] = field(repr=False)
    version: str  # changes whenever what the model sees when it writes a reply changes

    @property
    def same(self) -> str:
        """The prompt for telling whether two messages ask the same thing."""
        return self.sections[SAME]

    @property
    def voice(self) -> str:
        """The prompt for writing down a recording."""
        return self.sections[VOICE]

    @property
    def roman(self) -> str:
        """The prompt for spelling Hindi in Roman letters."""
        return self.sections[ROMAN]

    def for_audience(self, audience: Audience, examples: str = "") -> str:
        """The whole prompt: the rules, the style for this audience, then any examples."""
        prompt = self.sections[RULES].replace(STYLE_MARK, self._style(audience))
        if examples:
            prompt += "\n\n" + self.sections[EXAMPLES].replace(EXAMPLES_MARK, examples)
        return prompt

    def for_note(self, audience: Audience, examples: str = "") -> str:
        """The whole prompt for turning the owner's few words into a reply."""
        prompt = self.sections[NOTE].replace(STYLE_MARK, self._style(audience))
        return prompt.replace(EXAMPLES_MARK, examples or "(none yet)")

    def _style(self, audience: Audience) -> str:
        names = (EVERYONE, audience)
        style = [f"{name.title()}:\n{self.sections[name]}" for name in names if self.sections[name]]
        if not style:
            raise PromptError(f"Nothing is filled in under Everyone or {audience.title()}")
        return "\n\n".join(style)


def choose_file(private_dir: Path, sample: bool = False) -> tuple[Path, str]:
    """Return the instructions file to use, and a few words on whose it is."""
    private = private_dir / "agent.md"
    if sample:
        return EXAMPLE, "the generic example"
    if not private.exists():
        return EXAMPLE, f"the generic example, because there is no {private} yet"
    return private, f"your {private}"


def load_instructions(path: Path) -> Instructions:
    lines = _read(path)
    sections = {name: _filled(lines[name]) for name in SECTIONS}
    sections[RULES] = "\n".join(lines[RULES]).strip()
    # A file without these sections, such as one copied before they existed, uses the generic ones.
    for name in (EXAMPLES, NOTE, VOICE, ROMAN, SAME):
        own = "\n".join(lines[name]).strip()
        sections[name] = own or "\n".join(_read(EXAMPLE)[name]).strip()
    for name, mark in (
        (RULES, STYLE_MARK),
        (EXAMPLES, EXAMPLES_MARK),
        (NOTE, STYLE_MARK),
        (NOTE, EXAMPLES_MARK),
    ):
        if sections[name].count(mark) != 1:
            raise PromptError(f"The {name.title()} section must contain {mark} exactly once")
    content = "\0".join(sections[name] for name in SECTIONS if name not in (VOICE, ROMAN, SAME))
    return Instructions(sections, hashlib.sha256(content.encode()).hexdigest()[:12])


def _read(path: Path) -> dict[str, list[str]]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise PromptError(f"Can't read {path} as a text file") from None

    return _split(text)


def _split(text: str) -> dict[str, list[str]]:
    # Keep each comment's line breaks, so line numbers in errors stay right.
    text = COMMENT.sub(lambda comment: "\n" * comment[0].count("\n"), text)
    sections: dict[str, list[str]] = {name: [] for name in (*SECTIONS, UNUSED)}
    seen, current = set(), None
    for number, line in enumerate(text.splitlines(), start=1):
        if "<!--" in line:
            raise PromptError(f"Line {number}: this comment is never closed with -->")
        if line.startswith("## "):
            current = line[3:].strip().lower()
            if current not in sections:
                raise PromptError(
                    f"Line {number}: use only the headings Rules, Everyone, Friend, Family, Work, "
                    "Examples, Note, Voice, Roman and Same"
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
