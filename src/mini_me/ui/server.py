"""Serves the chat page, and does what its buttons ask."""

import asyncio
import base64
import binascii
import json
import socket
import sqlite3
import webbrowser
from collections.abc import AsyncIterator, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import AgentRunError

from mini_me import notes
from mini_me.assistant import AnswerError, Assistant, BusyError
from mini_me.clean import flags, tidy
from mini_me.config import Settings
from mini_me.doctor import find_chat_problem
from mini_me.draft import TooLongError
from mini_me.history import File, History
from mini_me.listen import MAX_BYTES, VoiceError
from mini_me.session import Chat, Desk, SetupError, needs_owner
from mini_me.types import Audience, Decision, Speaker

STATIC = Path(__file__).parent / "static"
HOST = "127.0.0.1"
PORT = 8420
TOO_LONG = "That message is too long for the model. Try a shorter part."
HEADERS = {
    # The page may only load its own files and talk to this server.
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self' blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class Message(BaseModel):
    text: str = Field(max_length=50_000)


class Attachment(BaseModel):
    """A photo, as a JPEG in base64, or the text of a file."""

    name: str = Field(max_length=200)
    kind: Literal["photo", "text"]
    data: str = Field(min_length=1, max_length=6_000_000)

    def to_file(self) -> File:
        if self.kind == "text":
            return File(self.name, self.data.encode(), is_photo=False)
        try:
            photo = base64.b64decode(self.data, validate=True)
        except binascii.Error:
            photo = b""
        if not photo.startswith(b"\xff\xd8\xff"):  # how every JPEG starts
            raise HTTPException(422, "That photo can't be used.")
        return File(self.name, photo, is_photo=True)


class Question(BaseModel):
    text: str = Field(default="", max_length=50_000)
    file: Attachment | None = None


class Choice(BaseModel):
    decision: Decision
    text: str = Field(default="", max_length=50_000)
    reason: str = Field(default="", max_length=1000)


class Office:
    """The desk and one chat each for friend and work. Used from one worker thread only,
    so drafts take turns."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.chats = {audience: Chat(audience) for audience in Audience}
        self._desk: Desk | None = None

    def desk(self) -> Desk:
        """Opened when first needed, so the page can load and explain if Ollama is off."""
        if self._desk is None:
            self._desk = Desk(self.settings)
        return self._desk

    def close(self) -> None:
        if self._desk:
            self._desk.__exit__()

    def home(self) -> dict:
        self.desk()  # so a setup problem shows now, not after a message
        return {audience: self.show(audience) for audience in Audience}

    def write(self, audience: Audience, text: str) -> dict:
        if not (text := tidy(text)):
            raise HTTPException(422, "Paste a message first.")
        self.desk().write(self.chats[audience], text)
        return self.show(audience)

    def rewrite(self, audience: Audience, note: str) -> dict:
        """Write the waiting draft again from the owner's few words."""
        chat = self.chats[audience]
        if not chat.draft:
            raise HTTPException(409, "There's no draft waiting.")
        if not (note := tidy(note)):
            raise HTTPException(422, "Type a few words first.")
        self.desk().write(chat, chat.draft.incoming, note)
        return self.show(audience)

    def listen(self, recording: bytes) -> dict:
        return {"text": self.desk().listen(recording)}

    def decide(self, audience: Audience, choice: Choice) -> dict:
        chat, text = self.chats[audience], tidy(choice.text)
        if not chat.draft:
            raise HTTPException(409, "There's no draft waiting.")
        if choice.decision is Decision.ACCEPT and needs_owner(chat.draft):
            raise HTTPException(422, "Only you can fill in the part in [brackets].")
        if choice.decision is Decision.EDIT and not text:
            raise HTTPException(422, "Write your reply first.")
        self.desk().decide(chat, choice.decision, text=text, reason=choice.reason.strip())
        return self.show(audience)

    def restart(self, audience: Audience) -> dict:
        """Forget what was said, before a message from someone else."""
        self.chats[audience] = Chat(audience)
        return self.show(audience)

    def show(self, audience: Audience) -> dict:
        """What the page needs to draw a chat."""
        chat = self.chats[audience]
        draft = chat.draft
        return {
            "turns": [{"mine": t.speaker is Speaker.ME, "text": t.text} for t in chat.turns],
            "draft": draft
            and {
                "incoming": draft.incoming,
                "text": draft.text,
                "examples": len(draft.example_ids),
                "flags": flags(draft.text),
                "needs_owner": needs_owner(draft),
                "answered_at": draft.answered_at,
            },
        }


def build_app(settings: Settings) -> FastAPI:
    office = Office(settings)
    worker = ThreadPoolExecutor(max_workers=1)
    assistant = Assistant(settings)

    async def work(task: Callable[..., dict], *args) -> dict:
        """Run it in the worker thread. Errors never quote a message."""
        try:
            return await asyncio.get_running_loop().run_in_executor(worker, task, *args)
        except SetupError as error:
            raise HTTPException(503, str(error)) from None
        except VoiceError as error:
            raise HTTPException(422, str(error)) from None
        except TooLongError:
            raise HTTPException(422, TOO_LONG) from None
        except AgentRunError:
            reason = await asyncio.to_thread(find_chat_problem, settings)
            raise HTTPException(
                502, reason or "The model gave no usable reply. Try again."
            ) from None
        except (sqlite3.Error, RuntimeError) as error:
            raise HTTPException(500, f"Database problem: {error}") from None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await asyncio.get_running_loop().run_in_executor(worker, office.close)
        worker.shutdown()

    # The built-in docs pages are off: they load scripts from the internet.
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.assistant = assistant

    @app.middleware("http")
    async def protect(request: Request, call_next):
        """Refuse requests made by other websites open in the same browser."""
        origin = request.headers.get("origin")
        if origin and origin != f"http://{request.headers.get('host')}":
            return JSONResponse({"detail": "Not allowed"}, 403)
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    # Added last, so it runs first. Stops a website posing as this server.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])

    @app.get("/")
    async def page():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/home")
    async def home():
        return {**await work(office.home), "assistant": _show_assistant(assistant)}

    @app.post("/api/chats/{audience}/draft")
    async def write(audience: Audience, message: Message):
        return await work(office.write, audience, message.text)

    @app.post("/api/chats/{audience}/note")
    async def rewrite(audience: Audience, note: Message):
        return await work(office.rewrite, audience, note.text)

    @app.post("/api/voice")
    async def listen(request: Request):
        recording = bytearray()
        async for part in request.stream():
            recording += part
            if len(recording) > MAX_BYTES:
                raise HTTPException(413, "That recording is too long.")
        return await work(office.listen, bytes(recording))

    @app.post("/api/chats/{audience}/decision")
    async def decide(audience: Audience, choice: Choice):
        return await work(office.decide, audience, choice)

    @app.post("/api/chats/{audience}/restart")
    async def restart(audience: Audience):
        return await work(office.restart, audience)

    @app.post("/api/assistant")
    async def ask_assistant(question: Question):
        """A line of JSON for each piece of the answer, then one with the chat and any problem."""
        text = question.text.strip()
        file = question.file.to_file() if question.file else None
        if not text and not file:
            raise HTTPException(422, "Type a message first.")
        try:
            pieces = assistant.ask(text, file)
        except BusyError:
            raise HTTPException(409, "It's still writing the last answer.") from None
        except TooLongError:
            raise HTTPException(422, TOO_LONG) from None

        async def lines() -> AsyncIterator[str]:
            try:
                async for piece in pieces:
                    yield json.dumps({"text": piece}) + "\n"
                problem = None
            except AnswerError as error:
                problem = str(error)
            yield json.dumps({"problem": problem, "chat": _show_assistant(assistant)}) + "\n"

        return StreamingResponse(lines(), media_type="application/x-ndjson")

    @app.post("/api/assistant/stop")
    async def stop_assistant():
        await assistant.stop()
        return {}

    @app.post("/api/assistant/restart")
    async def restart_assistant():
        await assistant.clear()
        return _show_assistant(assistant)

    @app.post("/api/assistant/chats/{chat}/open")
    async def open_saved(chat: int):
        with _saved_chats():
            await assistant.open(chat)
        return _show_assistant(assistant)

    @app.post("/api/assistant/chats/{chat}/delete")
    async def delete_saved(chat: int):
        with _saved_chats():
            await assistant.delete(chat)
        return _show_assistant(assistant)

    @app.post("/api/assistant/notes/remove")
    async def remove_note(note: Message):
        notes.remove(settings.private_dir, note.text)
        return _show_assistant(assistant)

    @app.get("/api/assistant/photos/{exchange}")
    async def photo(exchange: int):
        with _saved_chats(), History(settings.private_dir) as history:
            data = history.get_photo(exchange)
        if data is None:
            raise HTTPException(404, "There's no such photo.")
        return Response(data, media_type="image/jpeg")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


@contextmanager
def _saved_chats() -> Iterator[None]:
    try:
        yield
    except (sqlite3.Error, RuntimeError, OSError) as error:
        raise HTTPException(500, f"Database problem: {error}") from None


def _show_assistant(assistant: Assistant) -> dict:
    kept = notes.find(assistant.settings.private_dir)
    exchanges = [
        {
            "id": e.id,
            "question": e.question,
            "answer": e.answer,
            "cut": e.cut,
            "notes": [{"text": note, "kept": note in kept} for note in e.notes],
            "file": e.file and {"name": e.file.name, "photo": e.file.is_photo},
        }
        for e in assistant.exchanges
    ]
    with _saved_chats(), History(assistant.settings.private_dir) as history:
        saved = [{"id": s.chat, "title": s.title, "at": s.updated_at} for s in history.get_chats()]
    return {"exchanges": exchanges, "start": assistant.start, "saved": saved}


class _Server(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, assistant: Assistant):
        super().__init__(config)
        self.assistant = assistant

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        await self.assistant.stop()  # or Ctrl-C would wait for its whole answer
        await super().shutdown(sockets)


def run(settings: Settings, browser: bool = True) -> int:
    listener = _listen()
    address = f"http://{HOST}:{listener.getsockname()[1]}"
    print(f"mini_me is running at {address}\nPress Ctrl-C to stop it.")
    print("The page shows your messages, so don't open it in a browser that an AI can read.")
    if browser:
        webbrowser.open(address)  # it waits: the address already accepts connections
    # Quiet, so nothing about a chat ends up in the terminal.
    app = build_app(settings)
    config = uvicorn.Config(app, log_level="warning", access_log=False)
    try:
        _Server(config, app.state.assistant).run(sockets=[listener])
    except KeyboardInterrupt:
        pass
    return 0


def _listen() -> socket.socket:
    """Take the usual port, or any free one if it's busy. Only this machine can connect."""
    try:
        return socket.create_server((HOST, PORT))
    except OSError:
        return socket.create_server((HOST, 0))
