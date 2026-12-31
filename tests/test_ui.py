"""The chat page's server, with a stand-in model."""

import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelAPIError
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me import cli, doctor, session
from mini_me.config import Settings
from mini_me.prompt import EXAMPLE, load_instructions
from mini_me.ui import server

GUESS = load_instructions(EXAMPLE).guess
LOCAL = "http://127.0.0.1:8420"


class Model:
    reply = "haan bhai"
    guess = "family"
    fail = False

    def __init__(self):
        self.seen = []

    def __call__(self, messages, info):
        if self.fail:
            raise ModelAPIError("m", "private words")
        if info.instructions == GUESS:
            return ModelResponse(parts=[TextPart(self.guess)])
        self.seen.append([part.content for message in messages for part in message.parts])
        return ModelResponse(parts=[TextPart(self.reply)])


@pytest.fixture
def model(monkeypatch):
    model = Model()
    monkeypatch.setattr(doctor, "fetch_models", lambda settings: [{"name": "gemma4:12b"}])
    monkeypatch.setattr(session, "get_model", lambda settings: FunctionModel(model))
    Path("private").mkdir()
    Path("private/contacts.txt").write_text("Ravi = work\nAsha = friend\n")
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


def test_home_lists_the_contacts(client):
    home = client.get("/api/home").json()
    assert home["contacts"] == [
        {"name": "Asha", "audience": "friend"},
        {"name": "Ravi", "audience": "work"},
    ]
    assert home["chats"] == []


def test_a_contact_gets_a_draft_and_it_can_be_accepted(post):
    chat = post("", name="ravi")
    assert (chat["audience"], chat["certain"]) == ("work", True)
    draft = post("/0/draft", text="demo went well")["draft"]
    assert (draft["text"], draft["audience"]) == ("haan bhai", "work")
    chat = post("/0/decision", decision="accept")
    assert chat["draft"] is None
    assert chat["turns"] == [
        {"mine": False, "text": "demo went well"},
        {"mine": True, "text": "haan bhai"},
    ]
    assert saved() == [("work", "accept", "demo went well", "haan bhai", None)]


def test_nothing_is_saved_until_there_is_a_decision(post):
    post("", name="Asha")
    post("/0/draft", text="hi")
    assert saved() == []


def test_edits_join_the_chat_and_rejects_dont(post, model):
    post("", name="Asha")
    post("/0/draft", text="one")
    post("/0/decision", decision="edit", text="mera wala\nok")
    post("/0/draft", text="two")
    post("/0/decision", decision="reject", reason="too long")
    post("/0/draft", text="three")
    assert model.seen[-1] == ["one", "mera wala\nok", "three"]
    assert [row[1:] for row in saved()] == [
        ("edit", "one", "mera wala\nok", None),
        ("reject", "two", None, "too long"),
    ]


def test_someone_new_is_guessed_then_corrected_and_remembered(post, client):
    assert post("", name="Neha")["audience"] is None
    chat = post("/0/draft", text="khana khaya?")
    assert (chat["draft"]["audience"], chat["certain"]) == ("family", False)
    assert "Neha" not in Path("private/contacts.txt").read_text()
    chat = post("/0/audience", audience="friend")
    assert (chat["draft"]["audience"], chat["certain"]) == ("friend", True)
    assert chat["draft"]["incoming"] == "khana khaya?"
    assert {"name": "Neha", "audience": "friend"} in client.get("/api/home").json()["contacts"]


def test_each_person_has_one_chat_and_nameless_ones_are_new(post):
    assert post("", name="Asha")["id"] == 0
    post("/0/draft", text="hi")
    assert post("", name=" ASHA ")["draft"]["incoming"] == "hi"
    assert [post("")["id"], post("")["id"]] == [1, 2]


def test_a_similar_name_is_asked_about_not_merged(post, model):
    assert post("", name="Aasha") == {"similar": "Asha"}
    assert post("", name="Aasha", sure=True)["name"] == "Aasha"
    assert post("", name="aasha")["id"] == 0  # known from now on
    assert post("", name="Meera")["id"] == 1  # unlike any


def test_a_similar_name_is_found_after_a_restart(post, client):
    post("", name="Lob")
    post("/0/draft", text="hi")
    post("/0/decision", decision="accept")
    post("", name="")
    post("/1/draft", text="hi")
    post("/1/decision", decision="accept")
    with TestClient(server.build_app(Settings()), base_url=LOCAL) as again:
        assert again.post("/api/chats", json={"name": "Lobb"}).json() == {"similar": "Lob"}
        assert again.post("/api/chats", json={"name": "lob"}).json()["name"] == "lob"


def test_chats_dont_mix(post, model):
    post("", name="Asha")
    post("/0/draft", text="secret plan")
    post("/0/decision", decision="accept")
    post("", name="Ravi")
    post("/1/draft", text="hello")
    assert model.seen[-1] == ["hello"]


def test_starting_over_keeps_who_it_is(post):
    post("", name="Asha")
    post("/0/draft", text="hi")
    post("/0/decision", decision="accept")
    chat = post("/0/restart")
    assert (chat["turns"], chat["draft"], chat["audience"]) == ([], None, "friend")


def test_a_placeholder_cant_be_accepted(post, model):
    model.reply = "[need: are you free?]"
    post("", name="Asha")
    assert post("/0/draft", text="free?")["draft"]["needs_owner"]
    assert "brackets" in post("/0/decision", 422, decision="accept")["detail"]
    post("/0/decision", decision="edit", text="haan")
    assert len(saved()) == 1


def test_an_earlier_answer_is_suggested_with_its_date(post, model):
    model.reply = "[need: which gym?]"
    post("", name="Asha")
    assert post("/0/draft", text="which gym?")["draft"]["answered_at"] is None
    post("/0/decision", decision="edit", text="near the park")
    draft = post("/0/draft", text="which gym?")["draft"]
    assert (draft["text"], draft["needs_owner"]) == ("near the park", False)
    assert draft["answered_at"]


def test_a_promise_is_flagged(post, model):
    model.reply = "bhej dunga"
    post("", name="Asha")
    assert post("/0/draft", text="hi")["draft"]["flags"] == ["promise"]


def test_mistakes_get_a_clear_answer(post):
    assert "name" in post("", 422, name="bhai kal movie chalega?")["detail"]
    assert "gone" in post("/7/draft", 404, text="hi")["detail"]
    post("", name="Asha")
    assert "Paste" in post("/0/draft", 422, text="  \n ")["detail"]
    assert "no draft" in post("/0/decision", 409, decision="accept")["detail"]
    post("/0/draft", text="hi")
    assert "Write" in post("/0/decision", 422, decision="edit", text=" ")["detail"]


def test_a_failed_draft_hides_the_error(post, model):
    post("", name="Asha")
    model.fail = True
    assert post("/0/draft", 502, text="hi")["detail"].endswith("Try again.")
    model.fail = False
    assert post("/0/draft", text="hi")["draft"]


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


def test_a_broken_contacts_file_names_the_line(client):
    Path("private/contacts.txt").write_text("Secret\n")
    detail = client.get("/api/home").json()["detail"]
    assert "Line 1:" in detail and "Secret" not in detail


@pytest.mark.parametrize(
    "headers",
    [{"host": "evil.test"}, {"origin": "https://evil.test"}, {"origin": "null"}],
)
def test_other_websites_are_refused(client, headers):
    response = client.post("/api/chats", json={"name": "Asha"}, headers=headers)
    assert response.status_code in (400, 403)
    assert client.get("/api/home").json()["chats"] == []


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
