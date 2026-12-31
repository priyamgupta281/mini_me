# Contributing

Bug reports, ideas and pull requests are welcome. For anything large, open an issue first so we can agree on it.

## Never share real chats

`mini_me` handles private messages, so this comes before everything else:

- Use invented messages only, in issues, tests, screenshots and pull requests.
- Personal data stays in `private/`, which git ignores.
- Never skip the commit guard with `--no-verify`. If it blocks something harmless, open an issue.
- If you use an AI coding tool, don't let it read `private/` or `.env`.

## Set up

Follow the setup in the [README](README.md). This line turns on the commit guard, so run it in every clone:

```bash
git config core.hooksPath .githooks
```

To try things without touching your own data, point `mini_me` at an empty folder:

```bash
PRIVATE_DIR=$(mktemp -d) uv run mini_me
```

## Before a pull request

```bash
uv run ruff check .
uv run ruff format .
uv run mypy
uv run pytest
```

These need Ollama running:

```bash
uv run pytest -m ollama
uv run mini_me eval --auto
```

If you can't run them, say so in the pull request. GitHub runs everything except the live tests (`pytest -m ollama`), and runs the evals only if your change can affect a reply.

- Work on a branch. `main` only changes through pull requests.
- Keep each pull request to one change, with a test for it.
- If you fix a wrong reply, add its case to `src/mini_me/evals/auto.py`.
- Ask in an issue before adding a dependency.

## What won't be accepted

- Sending messages. `mini_me` only drafts.
- Using a cloud model by default, or weakening the check that keeps models local.
- Logging what messages say.
