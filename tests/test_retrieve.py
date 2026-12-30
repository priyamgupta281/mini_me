"""Finding similar examples. Only the live tests use the real Ollama."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me import cli, doctor, embed, session
from mini_me.config import Settings
from mini_me.embed import EmbedError
from mini_me.retrieve import find_similar, update_index
from mini_me.select import MAX_SIMILAR, pick_examples
from mini_me.store import Store
from mini_me.types import Audience, Origin, Pair, Split, Status

WORDS = ["movie", "money", "sick", "job"]
SETTINGS = Settings()


def pair(incoming, **changes):
    fields = {
        "source": "f",
        "conversation_id": incoming,
        "incoming": incoming,
        "my_reply": f"reply to {incoming}",
        "status": Status.APPROVED,
        "audience": Audience.FRIEND,
    }
    return Pair(**fields | changes)


@pytest.fixture
def ollama(monkeypatch):
    """Vectors that count known words. Returns the requests made."""
    calls = []

    def call(settings, path, body=None, timeout=5):
        if path == "/api/tags":
            return {"models": [{"name": "gemma4:12b"}, {"name": "embeddinggemma:latest"}]}
        calls.append(body)
        return {"embeddings": [[1.0, *(5.0 * (w in t) for w in WORDS)] for t in body["input"]]}

    monkeypatch.setattr(doctor, "call_ollama", call)
    monkeypatch.setattr(embed, "call_ollama", call)
    return calls


@pytest.fixture
def store():
    with Store(Path("private")) as store:
        yield store


def similar(store, message, max_tokens=5000):
    scores = find_similar(store, SETTINGS, message)
    picked = pick_examples(store, Audience.FRIEND, max_tokens, scores)
    return [example.pair.incoming for example in picked]


def test_the_most_similar_come_first(ollama, store):
    store.add_pairs([pair("money?"), pair("a movie and money"), pair("movie?")])
    assert update_index(store, SETTINGS) == 3
    assert similar(store, "movie tonight") == ["movie?", "a movie and money", "money?"]


def test_only_allowed_examples_are_returned_even_with_vectors(ollama, store):
    good = pair("movie")
    others = [
        replace(good, conversation_id="pending", status=Status.PENDING),
        replace(good, conversation_id="rejected", status=Status.REJECTED),
        replace(good, conversation_id="test", split=Split.TEST),
        replace(good, conversation_id="work", audience=Audience.WORK),
        replace(good, conversation_id="unset", audience=None),
    ]
    store.add_pairs([good, *others])
    update_index(store, SETTINGS)
    [vector] = {*store.get_embeddings("embeddinggemma").values()}
    store.add_embeddings("embeddinggemma", dict.fromkeys(range(1, 7), vector))
    scores = find_similar(store, SETTINGS, "movie")
    assert len(scores) == 6
    picked = pick_examples(store, Audience.FRIEND, 5000, scores)
    assert [example.pair.conversation_id for example in picked] == ["movie"]


def test_rejecting_an_indexed_example_stops_its_use(ollama, store):
    store.add_pairs([pair("movie")])
    update_index(store, SETTINGS)
    store.review_pair(1, Status.REJECTED)
    assert similar(store, "movie") == []


def test_unapproved_messages_are_never_sent_to_the_model(ollama, store):
    store.add_pairs([pair("movie", status=Status.PENDING), pair("job")])
    update_index(store, SETTINGS)
    assert [body["input"] for body in ollama] == [["title: none | text: job"]]


def test_only_new_examples_are_indexed(ollama, store):
    store.add_pairs([pair("movie")])
    assert [update_index(store, SETTINGS), update_index(store, SETTINGS)] == [1, 0]
    store.add_pairs([pair("job")])
    assert update_index(store, SETTINGS) == 1


def test_changing_the_model_rebuilds_the_index(ollama, store):
    store.add_pairs([pair("movie")])
    update_index(store, SETTINGS)
    assert update_index(store, Settings(embed_model="other")) == 1
    assert store.get_embeddings("embeddinggemma") == {}


def test_many_examples_go_in_batches_and_only_a_few_come_back(ollama, store):
    store.add_pairs([pair(f"movie {n}") for n in range(70)])
    assert update_index(store, SETTINGS) == 70
    assert [len(body["input"]) for body in ollama] == [32, 32, 6]
    assert len(similar(store, "movie")) == MAX_SIMILAR
    assert similar(store, "movie", max_tokens=0) == []


def test_the_owners_own_words_win_a_tie(ollama, store):
    store.add_pairs([pair("movie a"), pair("movie b", origin=Origin.REAL)])
    update_index(store, SETTINGS)
    assert similar(store, "movie") == ["movie b", "movie a"]


def test_an_empty_index_needs_no_model(ollama, store):
    assert find_similar(store, SETTINGS, "hi") == {}
    assert ollama == []


@pytest.mark.parametrize(
    "answer",
    [{}, {"embeddings": []}, {"embeddings": [[0.0, 0.0]]}, {"embeddings": ["x"]}, OSError("words")],
)
def test_a_bad_answer_is_one_clear_error(monkeypatch, answer):
    def call(*args, **kwargs):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(embed, "call_ollama", call)
    with pytest.raises(EmbedError) as error:
        embed.embed(SETTINGS, ["private words"], "")
    assert "words" not in str(error.value)


def test_the_index_command_prints_counts_only(ollama, capsys):
    with Store(Path("private")) as store:
        store.add_pairs([pair("movie")])
    assert cli.main(["index"]) == 0
    output = capsys.readouterr().out
    assert "Indexed 1 new examples." in output
    assert "movie" not in output


def test_index_says_when_the_model_is_missing(monkeypatch, capsys):
    monkeypatch.setattr(doctor, "fetch_models", lambda settings: [])
    assert cli.main(["index"]) == 1
    assert "ollama pull embeddinggemma" in capsys.readouterr().err


@pytest.fixture
def prompts(monkeypatch):
    """Run `mini_me reply` on one message. Returns the prompts the chat model got."""

    def run(message):
        lines, seen = iter([message, "", "x", "", "/exit"]), []

        def answer(messages, info):
            seen.append(info.instructions)
            return ModelResponse(parts=[TextPart("ok")])

        monkeypatch.setattr(session, "get_model", lambda settings: FunctionModel(answer))
        monkeypatch.setattr("builtins.input", lambda prompt="": next(lines))
        assert cli.main(["reply", "--to", "friend"]) == 0
        return seen

    return run


def test_reply_indexes_and_uses_the_similar_ones(ollama, prompts):
    with Store(Path("private")) as store:
        store.add_pairs([*(pair(f"money {n}") for n in range(10)), pair("movie?")])
    [prompt] = prompts("movie tonight")
    assert prompt.count("Reply: reply to ") == MAX_SIMILAR
    assert "reply to movie?" in prompt


def test_reply_still_works_if_searching_breaks(ollama, prompts, monkeypatch, capsys):
    with Store(Path("private")) as store:
        store.add_pairs([pair("money"), pair("movie")])

    def fail(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(embed, "call_ollama", fail)
    [prompt] = prompts("movie tonight")
    assert prompt.count("Reply: reply to ") == 2
    assert "using any that fit" in capsys.readouterr().err


STORED = [
    "can you lend me 500?",
    "kahan hai tu?",
    "how was the trip?",
    "got the job!!",
    "aaj bahut thak gaya",
    "papa hospital mein hai",
    "happy birthday bhai",
    "sorry yaar kal nahi aa paunga",
    "kya kar raha hai?",
    "khana kha liya?",
    "match dekha kal?",
    "my flight got delayed",
    "I failed the interview",
    "tu pagal hai kya",
    "bought a new phone",
]


@pytest.fixture(scope="module")
def live_store(tmp_path_factory):
    with Store(tmp_path_factory.mktemp("live")) as store:
        store.add_pairs([pair(text) for text in STORED])
        update_index(store, SETTINGS)
        yield store


@pytest.mark.ollama
@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("bhai paise chahiye the thode", "can you lend me 500?"),
        ("where are you", "kahan hai tu?"),
        ("trip kaisi rahi?", "how was the trip?"),
        ("I got promoted", "got the job!!"),
        ("so exhausted today", "aaj bahut thak gaya"),
        ("mummy ki tabiyat kharab hai", "papa hospital mein hai"),
        ("janamdin mubarak", "happy birthday bhai"),
        ("dinner ho gaya?", "khana kha liya?"),
        ("did you watch the game", "match dekha kal?"),
        ("train late hai", "my flight got delayed"),
        ("interview acha nahi gaya", "I failed the interview"),
    ],
)
def test_live_relevant_examples_are_near_the_top(live_store, message, expected):
    assert expected in similar(live_store, message)[:3]
