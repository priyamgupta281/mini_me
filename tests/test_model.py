import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from pydantic_ai import Agent
from pydantic_ai.exceptions import ModelAPIError

from mini_me.config import Settings
from mini_me.model import get_model

REPLY = {
    "id": "1",
    "object": "chat.completion",
    "created": 1,
    "model": "gemma4:12b",
    "choices": [
        {
            "index": 0,
            "finish_reason": "stop",
            "message": {"role": "assistant", "content": "haan bhai"},
        }
    ],
}


@pytest.fixture
def start_server():
    """Start small local servers that stand in for Ollama and record what they receive."""
    servers = []

    def start(redirect_to=None):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                received.append((self.path, json.loads(body)))
                self.send_response(307 if redirect_to else 200)
                if redirect_to:
                    self.send_header("Location", redirect_to)
                payload = b"" if redirect_to else json.dumps(REPLY).encode()
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}", received

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def ask(url, **settings):
    model = get_model(Settings(ollama_base_url=url, **settings))
    return Agent(model).run_sync("hello").output


def test_it_asks_the_configured_model_at_the_configured_address(start_server):
    url, received = start_server()
    assert ask(url, chat_model="another:3b") == "haan bhai"
    [(path, body)] = received
    assert path == "/v1/chat/completions"
    assert body["model"] == "another:3b"


def test_system_proxies_are_ignored(start_server, monkeypatch):
    url, received = start_server()
    proxy_url, proxied = start_server()
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, proxy_url)
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    ask(url)
    assert len(received) == 1
    assert proxied == []


def test_redirects_are_not_followed(start_server):
    elsewhere, leaked = start_server()
    url, _ = start_server(redirect_to=f"{elsewhere}/v1/chat/completions")
    with pytest.raises(ModelAPIError):
        ask(url)
    assert leaked == []


@pytest.mark.ollama
def test_live_model_replies_more_than_once():
    agent = Agent(get_model(Settings()))
    for _ in range(2):
        assert agent.run_sync("Reply with one short word.").output.strip()
