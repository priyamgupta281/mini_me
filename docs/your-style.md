# Your style

Everything the agent is told, its rules and your style, is in one Markdown file that's read each time it starts. `mini_me` comes with a generic one. This copies it to `private/agent.md`, unless you already have one:

```bash
uv run mini_me init
```

Fill in the `Everyone`, `Friend` and `Work` sections of that copy. Leave `Rules` as it is: it stops the agent making promises for you or denying it's an AI.

`mini_me` uses your copy whenever it exists. Add `--sample` to `mini_me chat` to compare with the generic one. Never fill in the generic one, `src/mini_me/agent.md`: it's public.

If your copy is older and has a `Family` section, it's ignored. You can delete it.

## What goes in `private/`

Everything personal lives in `private/`, a folder git ignores. It isn't in the download.

| File | What it is |
|---|---|
| `agent.md` | Your rules and how you write |
| `my-chats.txt`, or any name | [Example chats](importing.md) to import |

Both are optional, but replies only sound like you once `agent.md` is filled in. `mini_me` adds its own database and test scores to the same folder.

## Let an AI app write it

An AI app that already knows how you write, such as Muse, can fill in those three sections. Give it this prompt, followed by the three sections copied from the generic file:

```text
Describe how I write chat messages by filling in the template below.
- Keep every "##" heading and every label before a colon exactly as it is. Add no other headings.
- Write a short answer after each colon. If you aren't sure, leave it empty.
- Describe only how I write: languages, spelling, length, tone, humour, emoji, favourite phrases.
- Leave out names, places, phone numbers, facts about my life, and quotes from my chats.
- Reply with only the filled-in template.
```

Paste the answer over the same three sections in `private/agent.md`, and read it through before you use it. Then run `uv run mini_me chat` to try it.

Such an app is not local: whatever you share with it goes to the company that runs it, including other people's messages. To keep everything on your machine, fill in the sections yourself.
