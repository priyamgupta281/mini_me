from pathlib import Path

import pytest

import mini_me
from mini_me import cli
from mini_me.prompt import EXAMPLE, PromptError, load_instructions
from mini_me.types import Audience

FILE = """\
# Title

<!-- a note
on two lines -->

## Rules

Be kind.

- Reply:
{style}
The end.

## Everyone
- Emoji: none
- Humour:

## Friend
- Phrases:
  - "uff"
- Tone: teasing

## work
- Tone: formal
"""


@pytest.fixture
def load(tmp_path):
    def write_and_load(text):
        path = tmp_path / "agent.md"
        path.write_text(text, encoding="utf-8")
        return load_instructions(path)

    return write_and_load


def test_the_prompt_is_the_rules_with_this_audiences_style_inside(load):
    instructions = load(FILE)
    assert instructions.for_audience(Audience.FRIEND) == (
        "Be kind.\n\n- Reply:\n"
        'Everyone:\n- Emoji: none\n\nFriend:\n- Phrases:\n  - "uff"\n- Tone: teasing'
        "\nThe end."
    )
    assert "formal" in instructions.for_audience(Audience.WORK)
    assert "teasing" not in instructions.for_audience(Audience.WORK)
    no_work = load(FILE.replace("- Tone: formal", ""))
    assert "Work" not in no_work.for_audience(Audience.WORK)


def test_the_version_follows_what_the_model_sees(load):
    version = load(FILE).version
    assert load(FILE).version == version
    assert load(FILE.replace("a note", "another note")).version == version
    assert load(FILE.replace("Be kind", "Be brief")).version != version
    assert load(FILE.replace("teasing", "dry")).version != version
    assert load(FILE.replace("- Tone: formal", "- Tone: brisk")).version != version


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("## Everyone\n- secret: x\n## Secret boss\n", 3),
        ("## Friend\n- secret: x\n## friend\n", 3),
        ("<!-- one\ntwo -->\nsecret text\n## Friend\n", 3),
        ("## Friend\n<!-- secret\n- Tone: dry\n", 2),
    ],
)
def test_mistakes_name_the_line_but_not_the_text(load, text, line):
    with pytest.raises(PromptError) as error:
        load(text)
    assert f"Line {line}:" in str(error.value)
    assert "secret" not in str(error.value).lower()


@pytest.mark.parametrize("rules", ["", "no mark", "{style} {style}"])
def test_the_rules_must_say_once_where_the_style_goes(load, rules):
    with pytest.raises(PromptError, match="exactly once"):
        load(f"## Rules\n{rules}\n## Everyone\n- Tone: dry\n")


def test_a_guess_section_from_an_older_copy_is_ignored(load):
    before, after = load(FILE), load(FILE + "## Guess\nSay who it is.\n")
    assert after == before


def test_a_note_prompt_has_the_style_and_examples_but_not_the_rules(load):
    prompt = load(FILE + "## Note\nSay it.\n{style}\nLike:\n{examples}\n").for_note(
        Audience.WORK, "EX"
    )
    assert prompt == "Say it.\nEveryone:\n- Emoji: none\n\nWork:\n- Tone: formal\nLike:\nEX"


def test_an_older_copy_gets_the_generic_note_wording(load):
    assert "short note" in load(FILE).for_note(Audience.WORK)


def test_your_own_voice_wording_is_used_without_changing_the_version(load):
    assert "speech" in load(FILE).voice
    own = load(FILE + "## Voice\nWrite it down.\n")
    assert (own.voice, own.version) == ("Write it down.", load(FILE).version)


def test_the_note_section_must_say_where_the_style_goes(load):
    with pytest.raises(PromptError, match="Note section must contain {style}"):
        load(FILE + "## Note\n{examples}\n")


def test_an_audience_with_no_style_at_all_is_refused(load):
    instructions = load("## Rules\n{style}\n## Everyone\n- Tone:\n## Work\n- Tone: formal\n")
    with pytest.raises(PromptError, match="Everyone or Friend"):
        instructions.for_audience(Audience.FRIEND)


def test_a_missing_or_unreadable_file_is_explained(tmp_path):
    (tmp_path / "bad.md").write_bytes(b"\xff\xfe\xff")
    for name in ("missing.md", "bad.md"):
        with pytest.raises(PromptError, match="Can't read"):
            load_instructions(tmp_path / name)


def test_printing_instructions_hides_their_text(load):
    assert "teasing" not in f"{load(FILE)!r}"


def test_the_public_example_works_for_every_audience():
    instructions = load_instructions(EXAMPLE)
    prompts = {instructions.for_audience(audience) for audience in Audience}
    assert len(prompts) == 2
    for prompt in prompts:
        assert "Never deny being an AI" in prompt
        assert "PUBLIC" not in prompt  # the note at the top


def test_the_generic_instructions_are_part_of_the_package():
    assert EXAMPLE.parent == Path(mini_me.__file__).parent


def test_init_copies_them_once(capsys):
    path = Path("private/agent.md")
    assert cli.main(["init"]) == 0
    assert path.read_bytes() == EXAMPLE.read_bytes()
    assert path.stat().st_mode & 0o777 == 0o600
    path.write_text("mine")
    assert cli.main(["init"]) == 0
    assert path.read_text() == "mine"
    assert "wasn't changed" in capsys.readouterr().out
