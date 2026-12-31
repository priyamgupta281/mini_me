"""Choosing friend, family or work in the terminal, and correcting it."""

import sqlite3
from pathlib import Path

import pytest
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me import chat, cli, doctor, session

ASK_AGAIN = "Type friend, family or work."


@pytest.fixture
def run(monkeypatch):
    """Run a command with typed lines. Returns the audience each reply was written for."""

    def start(*command, typed):
        lines, written = iter(typed), []

        def respond(messages, info):
            styles = {"Friend:": "friend", "Family:": "family", "Work:": "work"}
            written.append(next(who for mark, who in styles.items() if mark in info.instructions))
            return ModelResponse(parts=[TextPart("ok")])

        monkeypatch.setattr(doctor, "fetch_models", lambda settings: [{"name": "gemma4:12b"}])
        for module in (chat, session):
            monkeypatch.setattr(module, "get_model", lambda settings: FunctionModel(respond))
        monkeypatch.setattr("builtins.input", lambda prompt="": next(lines))
        assert cli.main(list(command)) == 0
        return written

    return start


def saved():
    with sqlite3.connect("private/mini_me.db") as db:
        return [row[0] for row in db.execute("SELECT audience FROM drafts ORDER BY id")]


@pytest.mark.parametrize(
    ("answer", "audience"),
    [("friend", "friend"), (" Family ", "family"), ("WORK", "work"), ("Co-worker", "work")],
)
def test_the_answer_picks_the_style(run, answer, audience):
    assert run("reply", typed=[answer, "hi", "", "a", "/exit"]) == [audience]
    assert run("chat", typed=[answer, "hi", "/exit"]) == [audience]
    assert saved() == [audience]


def test_anything_else_is_asked_again(run, capsys):
    assert run("reply", typed=["", "Asha", "kal free hai?", "work", "hi", "", "a", "/exit"]) == [
        "work"
    ]
    assert capsys.readouterr().out.count(ASK_AGAIN) == 3


@pytest.mark.parametrize("command", ["reply", "chat"])
def test_you_can_leave_at_the_question(run, command):
    assert run(command, typed=["/exit"]) == []


def test_each_new_chat_asks(run):
    typed = ["work", "hi", "", "a", "/new", "family", "hi", "", "a", "/exit"]
    assert run("reply", typed=typed) == ["work", "family"]
    assert run("chat", typed=["work", "hi", "/new", "family", "hi", "/exit"]) == ["work", "family"]


@pytest.mark.parametrize("command", ["reply", "chat"])
def test_to_skips_the_question(run, command, capsys):
    typed = ["/new", "hi", *(["", "a"] if command == "reply" else []), "/exit"]
    assert run(command, "--to", "family", typed=typed) == ["family"]
    assert ASK_AGAIN not in capsys.readouterr().out


def test_correcting_a_draft_writes_it_again_and_lasts_for_the_chat(run):
    typed = ["friend", "hi", "", "/to family", "a", "again", "", "a", "/exit"]
    assert run("reply", typed=typed) == ["friend", "family", "family"]
    assert saved() == ["family", "family"]


def test_correcting_between_messages(run):
    assert run("reply", typed=["friend", "/to work", "hi", "", "a", "/exit"]) == ["work"]
    assert run("chat", typed=["friend", "hi", "/to work", "hi", "/exit"]) == ["friend", "work"]
    assert [path.name for path in Path("private").iterdir()] == ["mini_me.db"]
