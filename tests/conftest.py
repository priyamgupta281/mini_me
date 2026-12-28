import pytest

from mini_me.config import Settings


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch, tmp_path):
    """Keep the developer's own .env and environment out of the tests."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.chdir(tmp_path)
