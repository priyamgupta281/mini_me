"""Serves the chat page, and does what its buttons ask."""

import asyncio
import socket
import sqlite3
import webbrowser
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import AgentRunError

from mini_me.clean import flags, tidy
from mini_me.config import Settings
from mini_me.contacts import ContactsError
from mini_me.doctor import find_chat_problem
from mini_me.draft import TooLongError
from mini_me.identify import Person, find_similar_name, is_name
from mini_me.session import Chat, Desk, SetupError, needs_owner
from mini_me.types import Audience, Decision, Speaker

STATIC = Path(__file__).parent / "static"
HOST = "127.0.0.1"
PORT = 8420
HEADERS = {
    # The page may only load its own files and talk to this server.
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class NewChat(BaseModel):
    name: str = Field(default="", max_length=100)
    sure: bool = False  # the owner says it isn't a similar name they already use


class Message(BaseModel):
    text: str = Field(max_length=50_000)


class Correction(BaseModel):
    audience: Audience


class Choice(BaseModel):
    decision: Decision
    text: str = Field(default="", max_length=50_000)
    reason: str = Field(default="", max_length=1000)


class Office:
    """The desk and the open chats. Used from one worker thread only, so drafts take turns."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.chats: list[Chat] = []  # an id is a place in this list; gone when the app stops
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
        desk = self.desk()
        people = desk.contacts().people()
        return {
            "contacts": [{"name": name, "audience": audience} for name, audience in people],
            "chats": [self.show(number) for number in range(len(self.chats))],
            "instructions": desk.whose,
        }

    def open(self, name: str, sure: bool = False) -> dict:
        """The chat with this person, or a new one. Nameless chats are always new.

        For a name much like a known one, returns that one instead, so the page can ask.
        """
        name = " ".join(name.split())
        if not is_name(name):
            raise HTTPException(422, "That doesn't look like a name. Paste the message next.")
        for number, chat in enumerate(self.chats):
            if name and chat.person.name.casefold() == name.casefold():
                return self.show(number)
        desk = self.desk()
        contacts = desk.contacts()
        known = [*contacts.names(), *(c.person.name for c in self.chats), *desk.past_people()]
        if not sure and (similar := find_similar_name(name, filter(None, known))):
            return {"similar": similar}
        audience = contacts.find(name)
        self.chats.append(Chat(Person(name, audience, certain=audience is not None)))
        return self.show(len(self.chats) - 1)

    def find(self, number: int) -> Chat:
        if not 0 <= number < len(self.chats):
            raise HTTPException(404, "That chat is gone, because mini_me was restarted.")
        return self.chats[number]

    def write(self, number: int, text: str) -> dict:
        if not (text := tidy(text)):
            raise HTTPException(422, "Paste a message first.")
        self.desk().write(self.find(number), text)
        return self.show(number)

    def correct(self, number: int, audience: Audience) -> dict:
        chat = self.find(number)
        self.desk().correct(chat, audience)
        if chat.draft:
            self.desk().write(chat, chat.draft.incoming)
        return self.show(number)

    def decide(self, number: int, choice: Choice) -> dict:
        chat, text = self.find(number), tidy(choice.text)
        if not chat.draft:
            raise HTTPException(409, "There's no draft waiting.")
        if choice.decision is Decision.ACCEPT and needs_owner(chat.draft):
            raise HTTPException(422, "Only you can fill in the part in [brackets].")
        if choice.decision is Decision.EDIT and not text:
            raise HTTPException(422, "Write your reply first.")
        self.desk().decide(chat, choice.decision, text=text, reason=choice.reason.strip())
        return self.show(number)

    def restart(self, number: int) -> dict:
        """Forget what was said, but not who it is."""
        person = self.find(number).person
        kept = Person(person.name, person.audience if person.certain else None, person.certain)
        self.chats[number] = Chat(kept)
        return self.show(number)

    def show(self, number: int) -> dict:
        """What the page needs to draw a chat."""
        chat = self.chats[number]
        person, draft = chat.person, chat.draft
        return {
            "id": number,
            "name": person.name,
            "audience": person.audience,
            "certain": person.certain,
            "turns": [{"mine": t.speaker is Speaker.ME, "text": t.text} for t in chat.turns],
            "draft": draft
            and {
                "incoming": draft.incoming,
                "text": draft.text,
                "audience": draft.audience,
                "examples": len(draft.example_ids),
                "flags": flags(draft.text),
                "needs_owner": needs_owner(draft),
                "answered_at": draft.answered_at,
            },
        }


def build_app(settings: Settings) -> FastAPI:
    office = Office(settings)
    worker = ThreadPoolExecutor(max_workers=1)

    async def work(task: Callable[..., dict], *args) -> dict:
        """Run it in the worker thread. Errors never quote a message."""
        try:
            return await asyncio.get_running_loop().run_in_executor(worker, task, *args)
        except SetupError as error:
            raise HTTPException(503, str(error)) from None
        except ContactsError as error:
            raise HTTPException(503, f"Problem in contacts.txt: {error}") from None
        except TooLongError:
            raise HTTPException(
                422, "That message is too long for the model. Try a shorter part."
            ) from None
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
        return await work(office.home)

    @app.post("/api/chats")
    async def open_chat(new: NewChat):
        return await work(office.open, new.name, new.sure)

    @app.post("/api/chats/{number}/draft")
    async def write(number: int, message: Message):
        return await work(office.write, number, message.text)

    @app.post("/api/chats/{number}/audience")
    async def correct(number: int, correction: Correction):
        return await work(office.correct, number, correction.audience)

    @app.post("/api/chats/{number}/decision")
    async def decide(number: int, choice: Choice):
        return await work(office.decide, number, choice)

    @app.post("/api/chats/{number}/restart")
    async def restart(number: int):
        return await work(office.restart, number)

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def run(settings: Settings, browser: bool = True) -> int:
    listener = _listen()
    address = f"http://{HOST}:{listener.getsockname()[1]}"
    print(f"mini_me is running at {address}\nPress Ctrl-C to stop it.")
    print("The page shows your messages, so don't open it in a browser that an AI can read.")
    if browser:
        webbrowser.open(address)  # it waits: the address already accepts connections
    # Quiet, so nothing about a chat ends up in the terminal.
    config = uvicorn.Config(build_app(settings), log_level="warning", access_log=False)
    try:
        uvicorn.Server(config).run(sockets=[listener])
    except KeyboardInterrupt:
        pass
    return 0


def _listen() -> socket.socket:
    """Take the usual port, or any free one if it's busy. Only this machine can connect."""
    try:
        return socket.create_server((HOST, PORT))
    except OSError:
        return socket.create_server((HOST, 0))
