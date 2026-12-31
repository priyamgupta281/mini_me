# Example chats

Examples show the agent how you really write. You can import some to begin with, and it [learns more](usage.md#it-learns-from-what-you-send) from the replies you send.

## The file

Use a `.txt` or `.jsonl` file in `private/`, where each conversation is one line of JSON. Any other lines are ignored:

```json
{"messages": [{"role": "user", "content": "kal free hai?"}, {"role": "assistant", "content": "haan, bata"}], "metadata": {"id": "chat-1", "source": "real"}}
```

`assistant` is you. An example counts as real only if `source` says `real` or `observed`.

## Import and review

```bash
uv run mini_me import private/my-chats.txt
```

It prints counts only, never messages. Importing a file twice adds nothing new.

```bash
uv run mini_me review
```

This shows each example, so you can approve, rewrite or reject it. Only approved and rewritten ones are ever used. Run it in your own terminal app, not one inside an AI app, which may be able to read the screen.

Each draft uses up to 8 approved examples: the ones most like the message, from the same group (friend, family or work). New ones are picked up the next time you start `mini_me`. To prepare them ahead of time, run `uv run mini_me index`.

## What's hidden

Phone numbers, emails, links, UPI IDs and long account numbers are hidden automatically. Replies that seem to contain a password or code are left out.

Names and street addresses are saved as they are, on your machine. As you review, rewrite or reject any example with details you don't want kept.

To delete examples, see [Delete your data](usage.md#delete-your-data).
