"""Pre-commit guard: refuse to commit personal data. Prints paths, never content.

Standard library only, and compatible with the Python that ships with macOS.
"""

import re
import subprocess
import sys

DATABASE = re.compile(r"\.(db|sqlite3?)(-\w+)?$")
EXPORT_NAME = re.compile(r"whatsapp chat|(^|/)_chat\.txt$")
# "[12/03/2025, 9:41:07 PM] Name: text" and "12/03/25, 21:41 - Name: text"
EXPORT_LINE = re.compile(
    r"^\W?\[?\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4},? \d{1,2}[:.]\d{2}[^\n]{0,12}?(\]| -) [^\n:]+: ",
    re.MULTILINE,
)
# A clock time near the start of a line, as in "**Asha** (12/03/2025, 21:41): text"
MARKDOWN_TIME = re.compile(
    r"^[^\n]{0,60}?(?:\d{4}-\d{2}-\d{2}T|(?<![\w.:]))\d{1,2}:\d{2}(?::\d{2})?(?:\s?[ap]\.?m)?(?!\w)",
    re.MULTILINE | re.IGNORECASE,
)
# Field names that chat exporters use for whoever sent a message
SENDER_FIELD = re.compile(r'"(?:sender|author|from|from_?me|is_?from_?me|push_?name)"\s*:', re.I)
INVENTED_DATA = ("tests/", "examples/")


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE).stdout


def path_problem(path: str):
    lowered = path.lower()
    name = lowered.rsplit("/", 1)[-1]
    if "private" in lowered.split("/"):
        return "inside a private/ folder"
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return "environment file"
    if DATABASE.search(name):
        return "database file"
    if EXPORT_NAME.search(lowered):
        return "looks like a chat export"
    if name.endswith((".jsonl", ".ndjson")) and not path.startswith(INVENTED_DATA):
        return "JSON Lines data file"
    return None


def content_problem(path: str, content: bytes):
    if content.startswith(b"SQLite format 3\0"):
        return "database file"
    if not path.startswith(INVENTED_DATA):
        text = content.decode("utf-8", errors="ignore")
        if len(EXPORT_LINE.findall(text)) >= 3:
            return "contains lines that look like a chat export"
        if len(SENDER_FIELD.findall(text)) >= 3:
            return "contains records that look like chat messages"
        if path.lower().endswith((".md", ".markdown")) and len(MARKDOWN_TIME.findall(text)) >= 3:
            return "contains timestamped lines that look like a chat"
    return None


def main() -> int:
    staged = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT")
    problems = []
    for raw in filter(None, staged.split(b"\0")):
        path = raw.decode("utf-8", errors="surrogateescape")
        problem = path_problem(path) or content_problem(path, git("show", ":" + path))
        if problem:
            problems.append(f"  {path!r}: {problem}")
    if problems:
        print("Commit blocked: personal data must stay out of git.", file=sys.stderr)
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
