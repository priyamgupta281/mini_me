"""Setup checks behind `mini_me doctor`."""

import json
import subprocess
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass

from mini_me.config import Settings

OLLAMA_OFF = "not responding; open the Ollama app or run: ollama serve"
LOAD_SECONDS = 120  # a first load without a GPU took 35


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def call_ollama(settings: Settings, path: str, body: dict | None = None, timeout: int = 5) -> dict:
    """Call Ollama's own API. Ignores system proxies and redirects, so it stays local."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    request = urllib.request.Request(
        settings.ollama_base_url + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def fetch_models(settings: Settings) -> list[dict]:
    return call_ollama(settings, "/api/tags")["models"]


def _full_name(tag: str) -> str:
    return tag if ":" in tag else f"{tag}:latest"


def check_model(tag: str, installed: list[dict], allow_cloud: bool) -> Check:
    match = next((m for m in installed if m["name"] == _full_name(tag)), None)
    if match is None:
        return Check(f"Model {tag}", False, f"not installed; run: ollama pull {tag}")
    # A cloud model can be copied to an innocent-looking name; Ollama still reports its host.
    if match.get("remote_host") and not allow_cloud:
        return Check(f"Model {tag}", False, "runs in the cloud, not on this machine")
    return Check(f"Model {tag}", True, "installed")


def check_context(settings: Settings) -> Check:
    """Ollama cuts long prompts without saying so, so its limit must be at least ours."""
    name, needed = "Context length", settings.context_length
    try:
        # With no prompt, this only loads the model. Ollama picks the length when it loads.
        call_ollama(settings, "/api/generate", {"model": settings.chat_model}, LOAD_SECONDS)
        loaded = call_ollama(settings, "/api/ps")["models"]
        wanted = _full_name(settings.chat_model)
        actual = next(m["context_length"] for m in loaded if m["name"] == wanted)
    except (OSError, ValueError, KeyError, StopIteration):
        return Check(name, False, f"couldn't load {settings.chat_model} to check it")
    if actual >= needed:
        return Check(name, True, f"{actual} tokens")
    return Check(
        name,
        False,
        f"{actual} tokens, but mini_me needs {needed}; raise it in the Ollama app's settings, "
        f"or stop Ollama and run: OLLAMA_CONTEXT_LENGTH={needed} ollama serve",
    )


def find_chat_problem(settings: Settings) -> str | None:
    """Say why chatting can't work right now, or return None if it can."""
    return _find_problem(settings, settings.chat_model)


def find_embed_problem(settings: Settings) -> str | None:
    """Say why similar examples can't be found right now, or return None if they can."""
    return _find_problem(settings, settings.embed_model)


def _find_problem(settings: Settings, tag: str) -> str | None:
    try:
        installed = fetch_models(settings)
    except (OSError, ValueError, KeyError):
        return f"Ollama: {OLLAMA_OFF}"
    check = check_model(tag, installed, settings.allow_cloud)
    return None if check.ok else f"{check.name}: {check.detail}"


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True)


def run_checks(settings: Settings) -> Iterator[Check]:
    # Settings refuses to load with a non-local URL, unless ALLOW_CLOUD is set.
    yield Check(
        "Local only",
        not settings.allow_cloud,
        "ALLOW_CLOUD is true" if settings.allow_cloud else settings.ollama_base_url,
    )

    try:
        installed = fetch_models(settings)
    except (OSError, ValueError, KeyError):
        yield Check("Ollama", False, OLLAMA_OFF)
    else:
        yield Check("Ollama", True, "running")
        for tag in (settings.chat_model, settings.embed_model):
            check = check_model(tag, installed, settings.allow_cloud)
            yield check
            # A cloud model isn't loaded here, so there's nothing to measure.
            if tag == settings.chat_model and check.ok and not settings.allow_cloud:
                yield check_context(settings)

    ignored = _git("check-ignore", "-q", str(settings.private_dir / "probe")).returncode == 0
    yield Check("Private folder", ignored, "gitignored" if ignored else "NOT gitignored")

    hooked = _git("config", "core.hooksPath").stdout.strip() == ".githooks"
    fix = "off; run: git config core.hooksPath .githooks"
    yield Check("Commit guard", hooked, "on" if hooked else fix)
