# mini_me

A local agent that drafts chat replies in my voice. It drafts and I decide: it never sends anything. Models run on your own machine through [Ollama](https://ollama.com).

Early days: you can chat with it, and it follows instructions you write. See [PLAN.md](PLAN.md) and [TASK.md](TASK.md).

## Setup (macOS)

You need [uv](https://docs.astral.sh/uv/) and Ollama 0.11.10 or later, running.

```bash
uv sync
git config core.hooksPath .githooks
ollama pull gemma4:12b
ollama pull embeddinggemma
uv run mini_me doctor
```

The `git config` line turns on the commit guard, which blocks personal data. Run it in every clone.

To change models, copy `.env.example` to `.env`.

## Chat

```bash
uv run mini_me chat
```

Type as if you were a friend writing to you, one line per message, and it replies as you. Where only you know the answer, it leaves a placeholder such as `[need: do you want to go?]`. It can still guess wrongly, so read every reply. `/new` starts over, `/exit` quits, and nothing is saved.

Add `--to family` or `--to work` to change who you're writing to; the default is `friend`.

## Make it yours

Everything the agent is told, its rules and your style, is in one Markdown file that's read each time it starts. `examples/agent.md` is a generic version. Copy it and edit the copy:

```bash
mkdir -p private
cp -n examples/agent.md private/agent.md
```

`mini_me` uses `private/agent.md` when it exists, and the generic file when it doesn't. Add `--sample` to use the generic one anyway. Never fill in the copy in `examples/`: it's public.

## Context length

Ollama picks its context length from available memory, and it can be as low as 4,000 tokens, which silently cuts off long prompts. Use at least 8,192. With a model loaded, `ollama ps` shows the value in use; change it in the Ollama app's settings. `mini_me` warns you when a chat gets too long for 8,192; if you use another value, set `CONTEXT_LENGTH` in `.env` to match.

## Privacy

Personal data belongs in `private/`, which is gitignored. Only local Ollama is allowed unless you set `ALLOW_CLOUD=true`.

The commit guard recognises common chat export formats, not all of them, so treat it as a safety net.

## License

[MIT](LICENSE)
