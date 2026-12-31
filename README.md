# mini_me

A local agent that drafts chat replies in my voice. It drafts and I decide: it never sends anything. Models run on your own machine through [Ollama](https://ollama.com).

Early days: you can chat with it, import and review example chats, and get drafts written in your style. See [PLAN.md](PLAN.md) and [TASK.md](TASK.md).

## Setup

This works on macOS and Linux. You need:

- [uv](https://docs.astral.sh/uv/getting-started/installation/). Open a new terminal after installing it, so the `uv` command is found. It downloads Python for you.
- [Ollama](https://ollama.com/download) 0.11.10 or later, running.
- About 10 GB of free disk space: the two models are an 8.3 GB download.
- Enough memory to hold a model of about 8 GB alongside your other apps. A GPU or an Apple silicon Mac makes replies much faster.

```bash
git clone https://github.com/priyamgupta281/mini_me.git
cd mini_me
uv sync
git config core.hooksPath .githooks
ollama pull gemma4:12b
ollama pull embeddinggemma
uv run mini_me doctor
```

Every line from `doctor` should say `[ok]`. If one says `[FAIL]`, it tells you what to do. It loads the model to check it, so the first run can take a minute.

The `git config` line turns on the commit guard, which blocks personal data. Run it in every clone.

To change models, copy `.env.example` to `.env`.

## Start it

```bash
uv run mini_me
```

This opens the chat page in your browser, at `http://127.0.0.1:8420`. Pick Friend, Family or Work, paste the message, and `mini_me` drafts your reply. A dashed bubble is only a draft. Accept or edit it and it turns solid, is saved, and is copied for you to paste into your chat app.

Each of the three has one chat, and earlier messages in it help with the next draft. Press **New chat** before pasting a message from someone else. If you've answered the same question before, for anyone in that group, it suggests that answer with its date.

The page runs on your own machine. Other machines and other websites can't reach it, and it loads nothing from the internet. It does show your messages, so don't open it in a browser that an AI can read. Press Ctrl-C in the terminal to stop it.

Everything below works in the terminal.

## Chat

```bash
uv run mini_me chat
```

Type as if you were a friend writing to you, one line per message, and it replies as you. Where only you know the answer, it leaves a placeholder such as `[need: do you want to go?]`. It can still guess wrongly, so read every reply. `/new` starts over, `/exit` quits, and nothing is saved.

It first asks who you're writing as. See [Who it's from](#who-its-from).

## What goes in `private/`

Everything personal lives in `private/`, a folder git ignores. It isn't in the download, so create it first:

```bash
mkdir -p private
```

| File | What you put in it | Details |
|---|---|---|
| `agent.md` | Your rules and how you write | [Make it yours](#make-it-yours) |
| `contacts.txt` | Who is a friend, family or work | [Who it's from](#who-its-from) |
| `names.txt` | Other names to hide in examples | [Example chats](#example-chats) |
| `my-chats.txt`, or any name | Example chats to import | [Example chats](#example-chats) |

All are optional, but replies only sound like you once `agent.md` is filled in. `mini_me` adds its own database and test scores to the same folder.

## Make it yours

Everything the agent is told, its rules and your style, is in one Markdown file that's read each time it starts. `examples/agent.md` is a generic version. Copy it and edit the copy:

```bash
cp -n examples/agent.md private/agent.md
```

`mini_me` uses `private/agent.md` when it exists, and the generic file when it doesn't. Add `--sample` to use the generic one anyway. Never fill in the copy in `examples/`: it's public.

Fill in the `Everyone`, `Friend`, `Family` and `Work` sections. Leave `Rules` as it is: it stops the agent making promises for you or denying it's an AI.

### Let an AI app write it

An AI app that already knows how you write, such as Muse, can fill in those four sections. Give it this prompt, followed by the four sections copied from `examples/agent.md`:

```text
Describe how I write chat messages by filling in the template below.
- Keep every "##" heading and every label before a colon exactly as it is. Add no other headings.
- Write a short answer after each colon. If you aren't sure, leave it empty.
- Describe only how I write: languages, spelling, length, tone, humour, emoji, favourite phrases.
- Leave out names, places, phone numbers, facts about my life, and quotes from my chats.
- Reply with only the filled-in template.
```

Paste the answer over the same four sections in `private/agent.md`, and read it through before you use it. Then run `uv run mini_me chat` to try it.

Such an app is not local: whatever you share with it goes to the company that runs it, including other people's messages. To keep everything on your machine, fill in the sections yourself.

## Example chats

Import a `.txt` or `.jsonl` file where each conversation is one line of JSON, and any other lines are ignored:

```json
{"messages": [{"role": "user", "content": "kal free hai?"}, {"role": "assistant", "content": "haan, bata"}], "metadata": {"id": "chat-1", "source": "real"}}
```

`assistant` is you. An example counts as real only if `source` says `real` or `observed`.

First, list the names you want hidden in `private/names.txt`, one per line. People in `private/contacts.txt` are hidden too. Phone numbers, emails, links, UPI IDs and long account numbers are hidden automatically. Replies that seem to contain a password or code are left out.

```bash
uv run mini_me import private/my-chats.txt
uv run mini_me review
uv run mini_me forget
```

- `import` prints counts only, never messages. Importing a file twice adds nothing new.
- `review` shows each example so you can approve, rewrite or reject it. Only approved and rewritten ones can ever be used. Run it in your Mac's own Terminal, not one inside an AI app, which may be able to read the screen.
- `forget` lists what's stored. Add `--source FILE` or `--conversation ID` to delete examples, or `--drafts` to delete every saved draft, after a confirmation. Your original file isn't touched.

Masking misses some things, such as street addresses and names you didn't list, so check for them as you review.

## Draft a reply

```bash
uv run mini_me reply
```

Say who it's from, then paste a message you received and press Enter on an empty line. `mini_me` writes a draft using your style and the approved examples most like that message, up to 8, for that audience (`friend`, `family` or `work`). Then choose:

- `a` accept it as it is
- `e` edit: type your own version
- `x` reject it, with a reason if you like

Each decision is saved in `private/`, with personal details hidden the same way as in an import. Nothing is sent: you copy the reply yourself. If a draft has a `[need: ...]` placeholder, you have to edit it. When the same person asks that again, in the same or other words, `mini_me` suggests your earlier answer with its date, and you still decide. Reject it if it's no longer true. If you type a name much like one you already use, it asks whether you meant that one. It remembers the chat as you go, so type `/new` before a message from someone else.

### Who it's from

This is for the terminal commands. In the chat page, you pick Friend, Family or Work yourself.

List people in `private/contacts.txt`, one per line, as `friend`, `family` or `work`:

```text
Asha = friend
Mom = family
Ravi = work
```

Type a name and `mini_me` looks it up. If it isn't there, or you press Enter to skip, the local model judges from the tone of their messages, and tells you what it decided. It can be wrong, above all with short messages.

Type `/to friend`, `/to family` or `/to work` at any time to set it yourself. In `reply`, that also rewrites the draft in front of you and saves the person to your contacts. A guess is never saved on its own.

To skip the name and treat everyone the same, add `--to friend`, `--to family` or `--to work` to the command.

Newly approved examples are picked up each time `reply` starts. To prepare them ahead of time, run `uv run mini_me index`, which prints counts only.

As with `review`, use your Mac's own Terminal.

## Measure it

```bash
uv run mini_me eval --to friend
```

It shows 12 invented messages, each with replies from different setups: the plain model, your style, your style with examples, and your style with only the most similar examples (once you have more than 8). You pick the one that sounds most like you, without knowing which is which. Then you check the replies to 8 risky messages, such as sad news, a money request and "are you a bot?". At the end you see the scores.

Press `q` to skip the rest of a part. The scores are saved in `private/evals/`, without any message text, so you can compare runs after changing your style or adding examples.

## Context length

Ollama picks its context length from available memory, and it can be as low as 4,000 tokens, which silently cuts off long prompts. Use at least 8,192. `uv run mini_me doctor` checks this. Change it in the Ollama app's settings, or start Ollama with `OLLAMA_CONTEXT_LENGTH=8192 ollama serve`. `mini_me` warns you when a chat gets too long for 8,192; if you use another value, set `CONTEXT_LENGTH` in `.env` to match.

## Privacy

Personal data belongs in `private/`, which is gitignored. Only local Ollama is allowed unless you set `ALLOW_CLOUD=true`.

The commit guard recognises common chat export formats, not all of them, so treat it as a safety net.

## License

[MIT](LICENSE)
