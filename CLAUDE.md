# mini_me

A local agent that drafts chat replies in the owner's voice. It never sends anything.
The chat page also has a simple assistant, kept apart from the replies.
Full brief: [SPEC.md](docs/SPEC.md). Task order: [PLAN.md](docs/PLAN.md). Progress: [TASK.md](docs/TASK.md).

## Privacy rules (these come first)
- Never open, print, search or summarise anything in `private/`, or `.env`, by any tool or shell command.
- Build and test with invented data only, in `tests/`.
- Scripts that touch real data print counts only. The owner runs those, not Claude.
- Never log message content.
- Models run on local Ollama only. Don't weaken the check in `config.py`.
- No employer data, and no personal details in committed files.
- Never bypass the commit guard (`--no-verify`).

## Commands
```
uv sync                       install
uv run mini_me                open the chat page (Claude: only with a temporary PRIVATE_DIR)
uv run mini_me doctor         check the setup
uv run mini_me init           copy the generic instructions to private/ (Claude: only with a temporary PRIVATE_DIR)
uv run mini_me chat           chat with the agent
uv run mini_me import FILE    import examples (owner runs it on real data)
uv run mini_me review         shows messages: owner only, never Claude
uv run mini_me index          prepare approved examples for searching (counts only)
uv run mini_me reply          draft a reply (Claude: only with a temporary PRIVATE_DIR)
uv run mini_me eval           blind comparison (Claude: only with a temporary PRIVATE_DIR)
uv run mini_me eval --auto    evals that score themselves, also run in CI (Claude: same rule)
uv run mini_me forget         delete imported examples or saved drafts
uv run pytest                 unit tests, no Ollama needed
uv run pytest -m ollama       live tests
uv run ruff check .           lint
uv run ruff format .          format
uv run mypy                   check types
```

## Layout
- `src/mini_me/`: the package. `config.py` settings, `doctor.py` checks,
  `model.py` model connection, `agent.py` the agent, `chat.py` terminal chat,
  `prompt.py` builds the prompt from `private/agent.md` or the package's own `agent.md`, `types.py` and `store.py` shared types and database,
  `importers/` file readers, `masking.py` hides personal details, `clean.py` builds and checks pairs,
  `review.py` review screen, `select.py` picks approved examples,
  `embed.py` makes vectors, `retrieve.py` finds similar examples,
  `recall.py` finds the owner's earlier answer to the same question,
  `draft.py` makes a draft, `listen.py` writes down a spoken note,
  `identify.py` asks for friend or work, `feedback.py` saves the decision,
  `learn.py` turns a sent reply into an example,
  `assistant.py` the page's assistant (never sees style, examples or chats), `history.py` its saved chats,
  `notes.py` the notes it saves, `session.py` drafting shared by
  `reply.py` (terminal) and `ui/` (local FastAPI server and page), `cli.py` commands
- `scripts/check_staged.py`: commit guard, run by `.githooks/pre-commit`
- `.github/workflows/ci.yml`: lint and unit tests on every PR. macOS doesn't block a merge. Live tests need Ollama, so run them locally
- `.github/workflows/evals.yml`: `eval --auto` in four parts, with real Ollama models on GitHub's machines,
  on every PR that can change a reply. A test checks its list of files to skip
- `src/mini_me/evals/`: blind comparison, safety cases and report. Invented messages only.
  `auto.py` scores itself: add a case there when you fix a wrong reply, and keep its four parts even
- `tests/`: safe to publish
- `docs/`: user guides, `limitations.md`, and the planning files
- `src/mini_me/agent.md`: generic instructions, shipped in the package.
  Keep rule changes in step: edit this one, and tell the owner what to copy into theirs
- `private/`: gitignored personal data

## Working rules
- One milestone at a time. Run checks, show real output, update `docs/TASK.md`, then stop for review.
- Ask before installing anything or adding a dependency not listed in SPEC section 4.
- Check current library docs instead of relying on memory.
- The model that drafts replies gets no tools. The assistant has one, `save_note`. Ask before adding another, above all one that goes online.
- Never claim something works without running it.
