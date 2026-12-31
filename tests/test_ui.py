"""The chat page's server, with a stand-in model."""

import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelAPIError
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from test_listen import recording

from mini_me import cli, doctor, session
from mini_me.config import Settings
from mini_me.listen import MAX_BYTES
from mini_me.ui import server

LOCAL = "http://127.0.0.1:8420"


class Model:
    reply = "haan bhai"
    fail = False

    def __init__(self):
        self.seen = []

    def __call__(self, messages, info):
        if self.fail:
            raise ModelAPIError("m", "private words")
        self.seen.append([part.content for message in messages for part in message.parts])
        return ModelResponse(parts=[TextPart(self.reply)])


@pytest.fixture
def model(monkeypatch):
    model = Model()
    monkeypatch.setattr(doctor, "fetch_models", lambda settings: [{"name": "gemma4:12b"}])
    monkeypatch.setattr(session, "get_model", lambda settings: FunctionModel(model))
    Path("private").mkdir()
    return model


@pytest.fixture
def client(model):
    with TestClient(server.build_app(Settings()), base_url=LOCAL) as client:
        yield client


@pytest.fixture
def post(client):
    def send(path, expect=200, **body):
        response = client.post(f"/api/chats{path}", json=body)
        assert response.status_code == expect, response.text
        return response.json()

    return send


def saved():
    with sqlite3.connect("private/mini_me.db") as db:
        return db.execute(
            "SELECT audience, decision, incoming, final_text, reason FROM drafts JOIN feedback"
            " ON draft_id = id ORDER BY id"
        ).fetchall()


def test_there_is_one_chat_each_an_assistant_and_no_names(client):
    home = client.get("/api/home")
    empty = {"turns": [], "draft": None}
    assistant = {"exchanges": [], "start": 0}
    assert home.json() == {
        "friend": empty,
        "family": empty,
        "work": empty,
        "assistant": assistant,
    }


def test_a_draft_is_for_the_chosen_kind_and_can_be_accepted(post):
    assert post("/work/draft", text="demo went well")["draft"]["text"] == "haan bhai"
    chat = post("/work/decision", decision="accept")
    assert chat["draft"] is None
    assert chat["turns"] == [
        {"mine": False, "text": "demo went well"},
        {"mine": True, "text": "haan bhai"},
    ]
    assert saved() == [("work", "accept", "demo went well", "haan bhai", None)]


def test_nothing_is_saved_until_there_is_a_decision(post):
    post("/friend/draft", text="hi")
    assert saved() == []


def test_edits_join_the_chat_and_rejects_dont(post, model):
    post("/friend/draft", text="one")
    post("/friend/decision", decision="edit", text="mera wala\nok")
    post("/friend/draft", text="two")
    post("/friend/decision", decision="reject", reason="too long")
    post("/friend/draft", text="three")
    assert model.seen[-1] == ["one", "mera wala\nok", "three"]
    assert [row[1:] for row in saved()] == [
        ("edit", "one", "mera wala\nok", None),
        ("reject", "two", None, "too long"),
    ]


def test_chats_dont_mix_and_a_new_one_starts_empty(post, model):
    post("/friend/draft", text="secret plan")
    post("/friend/decision", decision="accept")
    post("/work/draft", text="hello")
    assert model.seen[-1] == ["hello"]
    assert post("/friend/restart") == {"turns": [], "draft": None}
    post("/friend/draft", text="hi")
    assert model.seen[-1] == ["hi"]


def test_a_placeholder_cant_be_accepted(post, model):
    model.reply = "[need: are you free?]"
    assert post("/friend/draft", text="free?")["draft"]["needs_owner"]
    assert "brackets" in post("/friend/decision", 422, decision="accept")["detail"]
    post("/friend/decision", decision="edit", text="haan")
    assert len(saved()) == 1


def test_a_note_writes_the_waiting_draft_again(post, model):
    model.reply = "[need: are you free?]"
    post("/work/draft", text="free?")
    model.reply = "Yes, I'm free."
    draft = post("/work/note", text="haan")["draft"]
    assert (draft["incoming"], draft["text"], draft["needs_owner"]) == (
        "free?",
        "Yes, I'm free.",
        False,
    )
    assert model.seen[-1] == ["Message: free?\nNote: haan"]
    post("/work/decision", decision="accept")
    assert saved() == [("work", "accept", "free?", "Yes, I'm free.", None)]


def test_a_note_needs_words_and_a_draft_and_a_failure_keeps_the_draft(post, model, client):
    assert "no draft" in post("/friend/note", 409, text="haan")["detail"]
    post("/friend/draft", text="free?")
    assert "few words" in post("/friend/note", 422, text=" ")["detail"]
    model.fail = True
    post("/friend/note", 502, text="haan")
    assert client.get("/api/home").json()["friend"]["draft"]["text"] == "haan bhai"


def test_a_spoken_note_comes_back_as_text_and_isnt_saved(client, model):
    model.reply = "kal subah"
    response = client.post("/api/voice", content=recording())
    assert response.json() == {"text": "kal subah"}
    assert saved() == []
    assert client.get("/api/home").json()["friend"]["draft"] is None


def test_a_recording_that_cant_be_used_is_explained(client):
    for content, status, reason in (
        (b"", 422, "format"),
        (recording(loudness=0), 422, "didn't hear"),
        (b"x" * (MAX_BYTES + 1), 413, "too long"),
    ):
        response = client.post("/api/voice", content=content)
        assert response.status_code == status
        assert reason in response.json()["detail"]
    headers = {"origin": "https://evil.test"}
    assert client.post("/api/voice", content=recording(), headers=headers).status_code == 403


def test_an_earlier_answer_is_suggested_with_its_date(post, model):
    model.reply = "[need: which gym?]"
    assert post("/friend/draft", text="which gym?")["draft"]["answered_at"] is None
    post("/friend/decision", decision="edit", text="near the park")
    draft = post("/friend/draft", text="which gym?")["draft"]
    assert (draft["text"], draft["needs_owner"]) == ("near the park", False)
    assert draft["answered_at"]
    post("/friend/restart")
    assert post("/friend/draft", text="which gym?")["draft"]["text"] == "near the park"
    assert post("/family/draft", text="which gym?")["draft"]["text"] == "[need: which gym?]"


def test_a_promise_is_flagged(post, model):
    model.reply = "bhej dunga"
    assert post("/friend/draft", text="hi")["draft"]["flags"] == ["promise"]


def test_mistakes_get_a_clear_answer(post):
    post("/boss/draft", 422, text="hi")
    assert "Paste" in post("/friend/draft", 422, text="  \n ")["detail"]
    assert "no draft" in post("/friend/decision", 409, decision="accept")["detail"]
    post("/friend/draft", text="hi")
    assert "Write" in post("/friend/decision", 422, decision="edit", text=" ")["detail"]


def test_a_failed_draft_hides_the_error(post, model):
    model.fail = True
    assert post("/friend/draft", 502, text="hi")["detail"].endswith("Try again.")
    model.fail = False
    assert post("/friend/draft", text="hi")["draft"]


def test_the_page_loads_and_explains_when_ollama_is_off(client, monkeypatch):
    def off(settings):
        raise OSError

    monkeypatch.setattr(doctor, "fetch_models", off)
    assert client.get("/").status_code == 200
    response = client.get("/api/home")
    assert response.status_code == 503
    assert "open the Ollama app" in response.json()["detail"]
    monkeypatch.setattr(doctor, "fetch_models", lambda settings: [{"name": "gemma4:12b"}])
    assert client.get("/api/home").status_code == 200  # a reload is enough once it's on


@pytest.mark.parametrize(
    "headers",
    [{"host": "evil.test"}, {"origin": "https://evil.test"}, {"origin": "null"}],
)
def test_other_websites_are_refused(client, headers):
    response = client.post("/api/chats/friend/draft", json={"text": "hi"}, headers=headers)
    assert response.status_code in (400, 403)
    assert client.get("/api/home").json()["friend"]["draft"] is None


def test_the_page_uses_nothing_from_the_internet(client):
    response = client.get("/")
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"
    for path in server.STATIC.iterdir():
        text = path.read_text().replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"https?://|@import|innerHTML", text), path.name
        assert client.get(f"/static/{path.name}").status_code == 200
    assert client.get("/docs").status_code == client.get("/openapi.json").status_code == 404


def test_it_listens_on_this_machine_only_and_copes_with_a_busy_port():
    with server._listen() as first, server._listen() as second:
        assert first.getsockname()[0] == second.getsockname()[0] == "127.0.0.1"
        assert first.getsockname()[1] != second.getsockname()[1]


@pytest.mark.parametrize(
    ("args", "browser"), [([], True), (["ui"], True), (["ui", "--no-browser"], False)]
)
def test_running_mini_me_opens_the_page(monkeypatch, args, browser):
    opened = []
    monkeypatch.setattr(server, "run", lambda settings, browser: opened.append(browser) or 0)
    assert cli.main(args) == 0
    assert opened == [browser]
