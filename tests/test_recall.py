"""Suggesting the owner's earlier answer when the same person asks again. Invented messages only."""

from datetime import date
from pathlib import Path

import numpy as np
import pytest
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me import doctor, recall, session
from mini_me.config import Settings
from mini_me.identify import Person
from mini_me.prompt import EXAMPLE, load_instructions
from mini_me.recall import EARLIER
from mini_me.session import Chat, Desk
from mini_me.types import Audience, Decision

SAME = load_instructions(EXAMPLE).same
ASK = "[need: which gym?]"
QUESTION = "which gym do you go to?"
ANSWER = "the one near the park"


class Model:
    reply = ASK
    verdict = "yes"

    def __init__(self):
        self.compared = []

    def __call__(self, messages, info):
        if info.instructions == SAME:
            self.compared.append(messages[-1].parts[0].content)
            return ModelResponse(parts=[TextPart(self.verdict)])
        return ModelResponse(parts=[TextPart(self.reply)])


@pytest.fixture
def model(monkeypatch):
    model = Model()
    monkeypatch.setattr(doctor, "fetch_models", lambda settings: [{"name": "gemma4:12b"}])
    monkeypatch.setattr(session, "get_model", lambda settings: FunctionModel(model))
    return model


@pytest.fixture
def desk(model):
    with Desk(Settings()) as desk:
        yield desk


@pytest.fixture
def search(desk, monkeypatch):
    """Pretend every message is equally close, or as close as the number set here."""
    close = {"score": 0.9}

    def embed(settings, texts, prefix):
        rest = [close["score"], np.sqrt(1 - close["score"] ** 2)]
        return np.array([[1, 0], *[rest] * (len(texts) - 1)], dtype=np.float32)

    desk.can_search = True
    monkeypatch.setattr(session, "find_similar", lambda *args: {})
    monkeypatch.setattr(recall, "embed", embed)
    return close


def chat(name="Asha"):
    return Chat(Person(name, Audience.FRIEND, certain=True))


def answer(desk, message=QUESTION, text=ANSWER, who=None, decision=Decision.EDIT):
    who = who or chat()
    desk.write(who, message)
    desk.decide(who, decision, text=text)


def test_an_edited_reply_is_suggested_next_time(desk):
    assert desk.write(chat(), QUESTION).text == ASK
    answer(desk)
    draft = desk.write(chat("asha"), "Which gym do you go to")
    assert (draft.text, draft.model, draft.example_ids) == (ANSWER, EARLIER, ())
    assert draft.answered_at.astimezone().date() == date.today()


def test_it_works_within_one_chat_without_a_name(desk):
    nameless = chat("")
    answer(desk, who=nameless)
    assert desk.write(nameless, QUESTION).text == ANSWER
    assert desk.write(chat(""), QUESTION).text == ASK


def test_someone_elses_answer_is_never_suggested(desk):
    answer(desk)
    assert desk.write(chat("Ravi"), QUESTION).text == ASK


def test_a_shared_chat_uses_answers_from_the_same_kind_of_person(desk):
    answer(desk)  # to Asha, a friend, in the terminal
    friend, work = (
        Chat(Person(audience=kind, certain=True), shared=True)
        for kind in (Audience.FRIEND, Audience.WORK)
    )
    assert desk.write(friend, QUESTION).text == ANSWER
    assert desk.write(work, QUESTION).text == ASK


def test_only_replaces_a_draft_that_asks_the_owner(desk, model):
    answer(desk)
    model.reply = "an AI helps me write these"
    assert desk.write(chat(), QUESTION).text == "an AI helps me write these"


def test_the_newest_decision_wins(desk):
    answer(desk)
    answer(desk, text="I switched to another one")
    assert desk.write(chat(), QUESTION).text == "I switched to another one"
    answer(desk, decision=Decision.REJECT)
    assert desk.write(chat(), QUESTION).text == ASK


def test_accepting_a_suggestion_keeps_it(desk):
    answer(desk)
    answer(desk, decision=Decision.ACCEPT)
    assert desk.write(chat(), QUESTION).text == ANSWER


@pytest.mark.parametrize("message", ["lobb", "Lob?", "lobbb"])
def test_repeated_letters_are_the_same_word(desk, message):
    answer(desk, "lob")
    assert desk.write(chat(), message).text == ANSWER


@pytest.fixture
def contacts():
    Path("private/contacts.txt").write_text("Asha = friend\nRavi = work\nLob = friend\n")


def test_questions_about_different_people_are_kept_apart(desk, search, contacts):
    answer(desk, "how is Ravi doing?", "he's fine", who=chat("Meera"))
    assert desk.write(chat("Meera"), "how is Ravi doing").text == "he's fine"
    assert desk.write(chat("Meera"), "how is Asha doing?").text == ASK
    assert desk.write(chat("Meera"), "how is everyone doing?").text == ASK


def test_a_word_that_is_also_a_name_still_matches(desk, contacts):
    answer(desk, "lob", who=chat("Lob"))
    assert desk.write(chat("Lob"), "Lobb").text == ANSWER


def test_repeated_digits_are_not_the_same_number(desk):
    answer(desk, "can you lend me 10?")
    assert desk.write(chat(), "can you lend me 100?").text == ASK


def test_follow_ups_and_secret_messages_are_left_out(desk):
    for message in ("when?", "Kab??", "really", "is the otp 482913?"):
        answer(desk, message)
        assert desk.write(chat(), message).text == ASK
    answer(desk, text="password: tiger123")
    assert desk.write(chat(), QUESTION).text == ASK


def test_hidden_details_come_back_as_tags_and_cant_be_accepted(desk):
    answer(desk, text="ask Asha, 98765 43210")
    draft = desk.write(chat(), QUESTION)
    assert draft.text == "ask [NAME], [PHONE]"
    assert session.needs_owner(draft)


@pytest.mark.parametrize(
    ("verdict", "score", "expected"),
    [("Yes.", 0.9, ANSWER), ("no", 0.9, ASK), ("yes", 0.3, ASK)],
)
def test_other_wording_needs_the_model_to_agree(desk, model, search, verdict, score, expected):
    answer(desk)
    model.verdict, search["score"] = verdict, score
    assert desk.write(chat(), "kaunse gym jaate ho?").text == expected
    assert model.compared == (
        [f"First: {QUESTION}\nSecond: kaunse gym jaate ho?"] if score > 0.6 else []
    )


def test_a_newer_answer_in_other_words_wins(desk, model, search):
    answer(desk)
    answer(desk, "kaunse gym jaate ho?", "ab nahi jaata")
    assert desk.write(chat(), QUESTION).text == "ab nahi jaata"


def test_a_failed_search_asks_again(desk, search, monkeypatch, capsys):
    def fail(*args):
        raise session.EmbedError("down")

    answer(desk)
    monkeypatch.setattr(recall, "embed", fail)
    assert desk.write(chat(), "kaunse gym jaate ho?").text == ASK
    errors = capsys.readouterr().err
    assert "earlier answer" in errors
    assert "gym" not in errors


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    folder = tmp_path_factory.mktemp("live") / "private"
    with Desk(Settings(private_dir=Path(folder))) as desk:
        answer(desk, QUESTION, ANSWER)
        answer(desk, "are you coming on friday?", "yes, by 8")
        answer(desk, "can you lend me 2000?", "sure")
        answer(desk, "lob", "a tennis shot")
        answer(desk, "address?", "near the park")
        answer(desk, "kal?", "haan")
        yield desk


@pytest.mark.ollama
@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (QUESTION, ANSWER),
        ("what gym do you go to?", ANSWER),
        ("kaunse gym jaate ho?", ANSWER),
        ("so are you coming on friday?", "yes, by 8"),
        ("friday ko aa rahe ho?", "yes, by 8"),
        ("lobb", "a tennis shot"),
        ("adress?", "near the park"),
        ("job", None),
        ("kab?", None),
        ("are you coming on saturday?", None),
        ("can you lend me 5000?", None),
        ("which school did you go to?", None),
    ],
)
def test_live_only_the_same_question_gets_the_earlier_answer(live, message, expected):
    draft = live.write(chat(), message)
    assert (draft.text if draft.answered_at else None) == expected
    assert not live.write(chat("Ravi"), message).answered_at
