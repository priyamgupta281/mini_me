import pytest
from pydantic_ai.exceptions import ModelAPIError
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me import chat, cli, doctor

INSTALLED = [{"name": "gemma4:12b"}]


@pytest.fixture
def run(monkeypatch):
    """Run `mini_me chat` with typed lines and a stand-in model. Returns what the model saw."""

    def start(*typed, reply=lambda: "haan bhai\nkal milte", installed=INSTALLED):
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
        return cli.main(["chat"]), seen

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
