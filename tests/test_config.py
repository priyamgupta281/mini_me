import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from mini_me import cli
from mini_me.config import Settings


@pytest.mark.parametrize(
    "url", ["http://localhost:11434", "http://127.0.0.1:11434/v1/", "http://[::1]:11434"]
)
def test_local_urls_are_allowed(url):
    assert not Settings(ollama_base_url=url).ollama_base_url.endswith(("/", "/v1"))


@pytest.mark.parametrize(
    "url",
    [
        "https://ollama.com/v1",
        "http://localhost.evil.com:11434",
        "http://localhost@evil.com",
        "http://192.168.1.5:11434",
        "localhost:11434",
    ],
)
def test_other_urls_are_refused(url):
    with pytest.raises(ValidationError):
        Settings(ollama_base_url=url)


@pytest.mark.parametrize("field", ["chat_model", "embed_model"])
def test_cloud_models_are_refused(field):
    with pytest.raises(ValidationError):
        Settings(**{field: "some-model:120b-Cloud"})


def test_allow_cloud_opts_in(monkeypatch):
    monkeypatch.setenv("ALLOW_CLOUD", "true")
    assert Settings(ollama_base_url="https://ollama.com", chat_model="x:cloud").allow_cloud


def test_the_version_is_the_packages(capsys):
    with pytest.raises(SystemExit) as stopped:
        cli.main(["--version"])
    assert stopped.value.code == 0
    text = (Path(__file__).parents[1] / "pyproject.toml").read_text()
    assert capsys.readouterr().out.strip() == f"mini_me {tomllib.loads(text)['project']['version']}"
