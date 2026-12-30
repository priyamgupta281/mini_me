"""`mini_me import`, `review` and `forget`, run the way the owner runs them."""

from pathlib import Path

import pytest

from mini_me.cli import main
from mini_me.importers.examples import read_examples
from mini_me.store import Store
from mini_me.types import Audience, Origin, Status

FIXTURES = Path(__file__).parent / "fixtures"
BASIC = FIXTURES / "examples_basic.txt"
SHORT = FIXTURES / "examples_short_replies.jsonl"


@pytest.fixture(autouse=True)
def names(tmp_path):
    (tmp_path / "private").mkdir()
    (tmp_path / "private" / "names.txt").write_text("Asha\n")


@pytest.fixture
def answer(monkeypatch):
    def set_answers(*lines):
        remaining = iter(lines)

        def reply(prompt=""):
            line = next(remaining, EOFError())
            if isinstance(line, BaseException):
                raise line
            return line

        monkeypatch.setattr("builtins.input", reply)

    return set_answers


def stored():
    with Store(Path("private")) as store:
        return store.get_pairs()


def by_id(conversation_id):
    return [pair for pair in stored() if pair.conversation_id == conversation_id]


def test_the_basic_file_imports_correctly():
    assert main(["import", str(BASIC)]) == 0
    pairs = stored()
    ids = [pair.conversation_id for pair in pairs]
    assert ids == ["basic-01", "basic-02", "basic-02", "basic-03", "basic-04", "basic-07"]
    assert all(pair.status is Status.PENDING and pair.audience is None for pair in pairs)
    assert [pair.conversation_id for pair in pairs if pair.origin is Origin.REAL] == ["basic-01"]
    assert pairs[0].my_reply == "abhi socha nahi\ntu bata"
    assert by_id("basic-04")[0].incoming == "call me on [PHONE]\nor mail [EMAIL]"
    assert by_id("basic-04")[0].my_reply == "ok [NAME]"


def test_import_prints_counts_and_no_message_text(capsys):
    main(["import", str(BASIC)])
    output = capsys.readouterr()
    assert "Added 6 examples: 1 real, 5 invented." in output.out
    assert "Skipped 1 records: broken JSON" in output.out
    assert "Skipped 2 records: layout not recognised" in output.out
    assert "Skipped 1 replies: password, key or code" in output.out
    # Every word that's in a message or the notes, but isn't in a plain report.
    words = (
        "plan socha bata historic aaunga 98765 Asha Tiger meme SYSTEMTEXT IGNOREDTEXT BROKENTEXT"
    )
    for word in [*words.split(), "ODDTEXT", "NOTARECORD", "basic-0"]:
        assert word not in output.out + output.err


def test_importing_twice_adds_nothing(capsys):
    main(["import", str(BASIC)])
    before = stored()
    main(["import", str(BASIC)])
    assert stored() == before
    assert "Added 0 examples" in capsys.readouterr().out


def test_repeated_short_replies_are_capped():
    main(["import", str(SHORT)])
    assert [pair.my_reply for pair in stored()] == ["haan", "Haaan!", "haan 😂", "nahi"]


def test_a_missing_file_is_explained(capsys):
    assert main(["import", "missing.txt"]) == 1
    assert "There is no file called missing.txt" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["binary.txt", "."])
def test_an_unreadable_file_is_explained(tmp_path, capsys, name):
    (tmp_path / "binary.txt").write_bytes(b"\xff\xfe\x00")
    assert main(["import", name]) == 1
    assert "Can't read" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("source", "origin"),
    [
        ('"observed"', Origin.REAL),
        ('"[OBSERVED]"', Origin.REAL),
        ('"real"', Origin.REAL),
        ('"synthetic, based on real"', Origin.INVENTED),
        ('"not real"', Origin.INVENTED),
        ('"unreal"', Origin.INVENTED),
        ("null", Origin.INVENTED),
        ("7", Origin.INVENTED),
    ],
)
def test_only_a_plain_real_label_counts_as_real(tmp_path, source, origin):
    path = tmp_path / "one.txt"
    path.write_text(
        '{"messages": [{"role": "user", "content": "a"}], "metadata": {"source": ' + source + "}}"
    )
    [conversation] = read_examples(path, {})
    assert conversation.origin is origin


def test_review_shows_nothing_until_enter_is_pressed(answer, capsys):
    main(["import", str(BASIC)])
    capsys.readouterr()
    answer(KeyboardInterrupt())
    assert main(["review"]) == 0
    output = capsys.readouterr().out
    assert "own Terminal app" in output
    assert "plan" not in output


def test_review_approves_rewrites_and_rejects(answer):
    main(["import", str(BASIC)])
    # real one first, then basic-02 twice, 03, 04 and 07
    answer("", "1", "e", "haha", "finally", "", "2", "x", "r", "3", "s", "q")
    main(["review"])
    [real] = by_id("basic-01")
    assert (real.status, real.audience) == (Status.APPROVED, Audience.FRIEND)
    rewritten, rejected = by_id("basic-02")
    assert (rewritten.status, rewritten.audience) == (Status.REWRITTEN, Audience.FAMILY)
    assert rewritten.my_reply == "haha\nfinally"
    assert rejected.status is Status.REJECTED
    [resolved] = by_id("basic-03")
    assert (resolved.status, resolved.my_reply) == (Status.REWRITTEN, "haan, main 11 baje aaungi")
    assert by_id("basic-04")[0].status is Status.PENDING


def test_unresolved_wording_cant_be_approved(answer, capsys):
    main(["import", str(BASIC)])
    answer("", "s", "s", "s", "1", "q")
    main(["review"])
    assert "Choose l or r first" in capsys.readouterr().out
    assert by_id("basic-03")[0].status is Status.PENDING


def test_undo_puts_the_last_one_back(answer):
    main(["import", str(BASIC)])
    before = by_id("basic-01")[0]
    answer("", "e", "changed", "", "1", "u", "q")
    main(["review"])
    after = by_id("basic-01")[0]
    assert (after.status, after.my_reply) == (Status.PENDING, before.my_reply)


def test_a_rewrite_hides_details_and_refuses_secrets(answer):
    main(["import", str(BASIC)])
    answer("", "e", "password: tiger", "", "e", "ok Asha", "", "1", "q")
    main(["review"])
    assert by_id("basic-01")[0].my_reply == "ok [NAME]"


def test_stopping_keeps_what_was_decided(answer):
    main(["import", str(BASIC)])
    answer("", "1", KeyboardInterrupt())
    assert main(["review"]) == 0
    assert by_id("basic-01")[0].status is Status.APPROVED


def test_a_reviewed_pair_survives_another_import(answer):
    main(["import", str(BASIC)])
    answer("", "e", "changed", "", "1", "q")
    main(["review"])
    main(["import", str(BASIC)])
    [pair] = by_id("basic-01")
    assert (pair.status, pair.my_reply) == (Status.REWRITTEN, "changed")
    assert len(stored()) == 6


def test_forget_asks_first_then_deletes(answer, capsys):
    main(["import", str(BASIC)])
    main(["import", str(SHORT)])
    assert main(["forget"]) == 0
    assert "examples_basic.txt: 6 examples" in capsys.readouterr().out
    answer("no")
    assert main(["forget", "--source", BASIC.name]) == 1
    assert len(stored()) == 10
    answer("yes")
    assert main(["forget", "--source", BASIC.name]) == 0
    assert {pair.source for pair in stored()} == {SHORT.name}
    answer("yes")
    assert main(["forget", "--conversation", "short-0"]) == 0
    assert len(stored()) == 3


def test_forgotten_text_is_gone_from_the_database_file(answer, capsys):
    main(["import", str(BASIC)])
    database = Path("private/mini_me.db")
    assert b"abhi socha nahi" in database.read_bytes()
    answer("yes")
    main(["forget", "--source", BASIC.name])
    assert b"abhi socha nahi" not in database.read_bytes()
    capsys.readouterr()
    main(["forget"])
    assert capsys.readouterr().out == "Nothing is stored.\n"


def test_forget_with_no_match_deletes_nothing(capsys):
    main(["import", str(BASIC)])
    assert main(["forget", "--source", "other.txt"]) == 1
    assert len(stored()) == 6
