import pytest
from pydantic_ai.exceptions import ModelAPIError
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me import chat, cli, doctor

INSTALLED = [{"name": "gemma4:12b"}]


@pytest.fixture
def run(monkeypatch):
    """Run `mini_me chat` with typed lines and a stand-in model. Returns what the model saw."""

    def start(*typed, args=(), reply=lambda: "haan bhai\nkal milte", installed=INSTALLED):
        lines, seen = iter(typed), []

        def answer(messages, info):
            seen.append(messages)
            return ModelResponse(parts=[TextPart(reply())])

        def type_line(prompt):
            line = next(lines, EOFError())
            if isinstance(line, BaseException):
                raise line
            return line

        monkeypatch.setattr(doctor, "fetch_models", lambda settings: installed)
        monkeypatch.setattr(chat, "get_model", lambda settings: FunctionModel(answer))
        monkeypatch.setattr("builtins.input", type_line)
        who = () if "--to" in args else ("--to", "friend")
        return cli.main(["chat", *who, *args]), seen

    return start


def test_it_replies_and_remembers_the_chat(run, capsys):
    code, seen = run("hi", "", "kal?", "/exit", "never sent")
    assert code == 0
    assert [len(messages) for messages in seen] == [1, 3]
    assert "you>  haan bhai\nyou>  kal milte\n" in capsys.readouterr().out


def test_new_forgets_the_chat(run):
    _, seen = run("hi", "/new", "hello")
    assert [len(messages) for messages in seen] == [1, 1]


@pytest.mark.parametrize("key", [EOFError(), KeyboardInterrupt()])
def test_ctrl_d_and_ctrl_c_quit_cleanly(run, key):
    code, _ = run(key)
    assert code == 0


def test_a_long_chat_gets_a_warning(run, capsys, monkeypatch):
    monkeypatch.setenv("CONTEXT_LENGTH", "600")
    run("hi")
    assert "too long" in capsys.readouterr().out


def test_a_failed_reply_keeps_the_chat_going_and_hides_the_error(run, capsys):
    results = iter([ModelAPIError("gemma4:12b", "private words"), "back again"])

    def reply():
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    code, seen = run("one", "two", reply=reply)
    output = capsys.readouterr()
    assert code == 0
    assert len(seen[1]) == 1  # the failed message isn't in the history
    assert "Try again" in output.err
    assert "back again" in output.out
    assert "private words" not in output.out + output.err


def test_a_missing_model_says_how_to_get_it(run, capsys):
    code, seen = run("hi", installed=[])
    assert (code, seen) == (1, [])
    assert "ollama pull gemma4:12b" in capsys.readouterr().err


def test_a_disguised_cloud_model_is_refused(run, capsys):
    code, seen = run("hi", installed=[{"name": "gemma4:12b", "remote_host": "https://x.test"}])
    assert (code, seen) == (1, [])
    assert "cloud" in capsys.readouterr().err


def test_ollama_being_off_gives_a_helpful_message(monkeypatch, capsys):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1")
    assert cli.main(["chat"]) == 1
    assert "open the Ollama app" in capsys.readouterr().err


def test_nothing_is_written_to_disk(run, tmp_path):
    run("hi", "kal?")
    assert list(tmp_path.iterdir()) == []


def test_a_bad_setting_is_named(monkeypatch, capsys):
    monkeypatch.setenv("CONTEXT_LENGTH", "0")
    assert cli.main(["chat"]) == 2
    assert "CONTEXT_LENGTH" in capsys.readouterr().err


def write_private(folder, text="## Rules\nBe kind.\n{style}\n## Friend\n- Tone: teasing\n"):
    (folder / "private").mkdir()
    (folder / "private" / "agent.md").write_text(text)


def test_your_file_is_the_whole_prompt(run, tmp_path):
    write_private(tmp_path)
    _, [messages] = run("hi")
    assert messages[0].instructions == "Be kind.\nFriend:\n- Tone: teasing"


def test_to_chooses_the_audience(run, tmp_path):
    write_private(tmp_path, "## Rules\n{style}\n## Friend\n- a: b\n## Work\n- Tone: formal\n")
    _, [messages] = run("hi", args=["--to", "work"])
    assert messages[0].instructions == "Work:\n- Tone: formal"


def test_edits_apply_at_the_next_start(run, tmp_path):
    write_private(tmp_path)
    run("hi")
    path = tmp_path / "private" / "agent.md"
    path.write_text(path.read_text().replace("teasing", "dry"))
    _, [messages] = run("hi")
    assert "dry" in messages[0].instructions


def test_your_file_is_named_but_never_shown(run, tmp_path, capsys):
    write_private(tmp_path)
    run("hi")
    output = capsys.readouterr()
    assert "Instructions: your private/agent.md, version" in output.out
    assert "teasing" not in output.out + output.err


def test_without_your_file_it_uses_the_example_and_says_so(run, capsys):
    _, [messages] = run("hi")
    assert "Never deny being an AI" in messages[0].instructions
    assert "the generic example, because there is no private/agent.md" in capsys.readouterr().out


def test_sample_ignores_your_file(run, tmp_path):
    write_private(tmp_path)
    _, [messages] = run("hi", args=["--sample"])
    assert "teasing" not in messages[0].instructions


def test_a_broken_file_stops_the_chat_with_its_line(run, tmp_path, capsys):
    write_private(tmp_path, "## Boss\n")
    code, seen = run("hi")
    assert (code, seen) == (1, [])
    assert "Problem in private/agent.md: Line 1:" in capsys.readouterr().err
