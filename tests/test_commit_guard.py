"""Runs the real hook in a throwaway repository, with invented data."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
CHAT = "".join(f"[12/03/2025, 9:4{i}:07 PM] Asha: hello {i}\n" for i in range(4))
CHAT_24H = "".join(f"12/03/25, 21:4{i} - Asha: hello {i}\n" for i in range(4))

RECORD = '{"timestamp": "2025-03-12T21:41:07", "sender": "Asha", "text": "hello"}\n'
MD_BOLD = "# Chat\n" + "".join(f"**Asha** (12/03/2025, 21:4{i}): hello\n" for i in range(4))
MD_HEADINGS = "".join(f"### 2025-03-12T21:4{i}:07 Asha\nhello\n" for i in range(4))
MD_TIME_ONLY = "## 12 March\n" + "".join(f"- 9:4{i}pm Asha: hello\n" for i in range(4))


@pytest.fixture
def commit(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    for folder in (".githooks", "scripts"):
        shutil.copytree(ROOT / folder, repo / folder)

    def git(*args):
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        command = ["git", *identity, "-c", "core.hooksPath=.githooks", *args]
        return subprocess.run(command, cwd=repo, capture_output=True, text=True)

    git("init", "-q")

    def commit(path, content="x"):
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        git("add", "-f", path)  # -f: the guard must hold even when .gitignore is bypassed
        return git("commit", "-qm", "test")

    return commit


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("private/notes.txt", "x"),
        ("Private/notes.txt", "x"),
        ("sub/private/notes.txt", "x"),
        (".env", "x"),
        (".env.local", "x"),
        ("data.db", "x"),
        ("data.sqlite3-wal", "x"),
        ("innocent.bin", "SQLite format 3\0"),
        ("WhatsApp Chat with Asha.zip", "x"),
        ("_chat.txt", "x"),
        ("notes.txt", CHAT),
        ("notes.txt", CHAT_24H),
        ("chats.jsonl", RECORD),
        ("src/Chats.JSONL", RECORD),
        ("chats.json", RECORD * 3),
        ("chat.md", MD_BOLD),
        ("chat.md", MD_HEADINGS),
        ("chat.md", MD_TIME_ONLY),
    ],
)
def test_personal_data_is_blocked(commit, path, content):
    result = commit(path, content)
    assert result.returncode != 0
    assert "Commit blocked" in result.stderr
    assert "hello" not in result.stderr


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("src/app.py", "x = 1"),
        (".env.example", "A=1"),
        ("tests/fixtures/chat.txt", CHAT),
        ("tests/fixtures/chat.jsonl", RECORD * 4),
        ("README.md", "Run gemma4:12b at http://127.0.0.1:11434\n" * 4),
        ("PLAN.md", "**Done when:** it works\n" * 8),
    ],
)
def test_safe_files_are_allowed(commit, path, content):
    result = commit(path, content)
    assert result.returncode == 0, result.stderr
