import pytest

from mini_me import doctor
from mini_me.cli import main
from mini_me.config import Settings

INSTALLED = [{"name": "gemma4:12b"}, {"name": "embeddinggemma:latest"}]


def results(settings=None):
    return {c.name: c for c in doctor.run_checks(settings or Settings())}


def test_models_present(monkeypatch):
    monkeypatch.setattr(doctor, "fetch_models", lambda s: INSTALLED)
    checks = results()
    assert checks["Model gemma4:12b"].ok
    assert checks["Model embeddinggemma"].ok


def test_missing_model_says_how_to_get_it(monkeypatch):
    monkeypatch.setattr(doctor, "fetch_models", lambda s: [])
    check = results()["Model gemma4:12b"]
    assert not check.ok
    assert "ollama pull gemma4:12b" in check.detail


def test_renamed_cloud_model_is_caught():
    disguised = [{"name": "friendly:latest", "remote_host": "https://ollama.com"}]
    assert not doctor.check_model("friendly", disguised, allow_cloud=False).ok


def test_ollama_off_is_a_message_not_a_crash(monkeypatch, capsys):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1")
    assert main(["doctor"]) == 1
    assert "[FAIL] Ollama: not responding" in capsys.readouterr().out


def test_bad_url_is_a_message_not_a_crash(monkeypatch, capsys):
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://example.com")
    assert main(["doctor"]) == 2
    assert "not on this machine" in capsys.readouterr().err


def test_cloud_opt_in_warns(monkeypatch, capsys):
    monkeypatch.setenv("ALLOW_CLOUD", "true")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1")
    main(["doctor"])
    assert "may leave this machine" in capsys.readouterr().err


@pytest.mark.ollama
def test_live_setup():
    checks = results()
    assert checks["Ollama"].ok
    assert checks["Model gemma4:12b"].ok
    assert checks["Model embeddinggemma"].ok
