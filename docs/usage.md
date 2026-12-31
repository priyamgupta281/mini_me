# Using it

## The chat page

```bash
uv run mini_me
```

This opens the page in your browser, at `http://127.0.0.1:8420`. Press Ctrl-C in the terminal to stop it.

Pick Friend or Work at the top. Each has one chat, and earlier messages in it help with the next draft. Press **New chat** before pasting a message from someone else.

A dashed bubble is only a draft. Accept or edit it and it turns solid, is saved, and is copied for you to paste into your chat app.

### When it asks you

If only you know the answer, the draft has a placeholder, such as `[need: are you free on Saturday?]`, and a box opens for you. Type a few words in English or Hinglish, such as `kal subah`, and `mini_me` writes the full reply in your style. **Use as is** skips the rewriting.

A rewrite can add or change something, so read it before you accept. Your note isn't saved, only the final reply.

### Speaking

Press the microphone and speak in Hindi, English or both, for up to 30 seconds. Press it again to stop. The words appear in the box, so you can fix them: very short phrases are sometimes misheard. Hindi is spelt in Roman letters.

One microphone is for your note. The other, beside **Draft**, is for their message, when you can't copy it.

The recording stays on your machine and isn't saved. Your browser asks to use the microphone the first time.

### Earlier answers

When you're asked the same thing again, in the same or other words, `mini_me` suggests your earlier answer with its date. You still decide.

Answers are shared within friend or work, so one you gave a friend can come up for another friend. Reject it if it isn't right this time.

## The assistant

The **Assistant** tab is for anything other than replies: writing, translating, summarising text you paste, ideas or code. It answers as an assistant, not as you. You can speak to it too.

- **Stop** ends an answer early and keeps what's there. The other tabs wait while it writes, because Ollama answers one thing at a time.
- **Copy** takes a whole answer, or one block of code.
- An answer can be about 1,500 words. If it stops at that limit, it says so: type "go on" for more.
- It remembers the chat, until it gets long. Then it forgets the oldest messages, and a line shows where. A bigger [context length](#context-length) helps.

**Photos and files.** Press the paperclip to add a photo or a text file, or paste a picture. You can add one to each message. Text files can be anything made of plain text, such as `.txt`, `.md`, `.csv` or code. It can't read PDF or Word files, so paste the part you need. Photos are made smaller first, which also removes hidden details such as where they were taken.

**Notes.** Say "save a note: the spare key is with Asha", or "note kar le ...". What it saved shows under the answer, with **Remove** beside it. In any later chat you can ask "where's my spare key?". Notes are lines in `private/notes.md`, which you can open and edit yourself. If you have too many to fit, it sees the ones that share words with your question, then the newest.

**Earlier chats.** Chats are saved as you go, in `private/assistant.db`. Press **New chat** to see the earlier ones, open one to carry on, or delete it. To delete them all, run `uv run mini_me forget --assistant`. That keeps your notes.

It can't use the internet, open other files, set reminders or send anything. It can be wrong, so check what matters. It never sees your style, examples or replies, and `mini_me` never learns from it.

## It learns from what you send

When you accept or edit a draft, it becomes an example of how you write, for that group only. Your own edits count for more than drafts you only accept. Rejected drafts are never used.

Some replies are left out: anything only you could answer, replies written from a note, promises, money, personal details, and anything about an AI.

To undo it, run `uv run mini_me forget --learned`.

## In the terminal

Use your own terminal app, not one inside an AI app, which may be able to read the screen.

### Draft a reply

```bash
uv run mini_me reply
```

Type `friend` or `work`, then paste a message and press Enter on an empty line. Then choose:

- `a` accept it as it is
- `n` note: type a few words, and it writes the full reply
- `e` edit: type your own version
- `x` reject it, with a reason if you like

`/new` starts a new chat, and `/exit` quits.

### Chat with it

```bash
uv run mini_me chat
```

Type as if you were a friend writing to you, one line per message, and it replies as you. Nothing is saved, and your examples aren't used. `/new` starts over, and `/exit` quits.

### Change who it's for

`/to friend` or `/to work` changes it at any time. In `reply`, that also rewrites the draft in front of you.

To skip the question at the start, add `--to friend` or `--to work` to the command.

## Delete your data

```bash
uv run mini_me forget
```

This lists what's stored. Add one of these to delete, after a confirmation:

- `--learned`: what it learned from your replies
- `--drafts`: every saved draft, and what was learned from them
- `--source FILE` or `--conversation ID`: imported examples. Your original file isn't touched.
- `--assistant`: every chat with the assistant. Your notes stay in `private/notes.md`.

## Settings

To change models, copy `.env.example` to `.env`.

### Context length

Ollama picks its context length from available memory. It can be as low as 4,000 tokens, which silently cuts off long prompts. Use at least 8,192: change it in the Ollama app's settings, or start Ollama like this:

```bash
OLLAMA_CONTEXT_LENGTH=8192 ollama serve
```

`uv run mini_me doctor` checks it. `mini_me` warns you when a chat gets too long for 8,192. If you use another value, set `CONTEXT_LENGTH` in `.env` to match.
