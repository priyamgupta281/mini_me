# Changelog

What changed for people who use `mini_me`. Releases follow the version in `pyproject.toml`. From now on, tags have three parts, such as `v4.1.0`.

## Unreleased

- Family is gone, so you pick Friend or Work. Family examples and replies you saved are kept but no longer used, and a `Family` section in your `private/agent.md` is ignored.
- The chat page has an **Assistant** tab, for writing, translating, summarising, ideas or code. It's local, and separate from your replies.
- The Assistant's chats are saved on your computer, and you can go back to them or delete them. `mini_me forget --assistant` deletes them all.
- The Assistant can read a photo or a text file you add, and save short notes when you ask it to. Notes are in `private/notes.md`, a plain file you can edit.
- `mini_me` learns how you write from drafts you accept or edit. `mini_me forget --learned` undoes it, and `forget --drafts` now deletes what was learned too.
- `mini_me` works when it's installed as a package. `mini_me init` makes your `private/agent.md`.
- `mini_me --version` prints the version.
- There's a new logo: two speech bubbles with faces, a big one and a mini one.

## v4, 2026-12-31

- `mini_me eval --auto` sends invented messages through the agent and scores the replies itself. It also runs on every pull request.

## v3.2, 2026-12-31

- The Speak buttons show a microphone, and a red stop square while recording.

## v3.1, 2026-12-31

- A second Speak button, beside Draft, for a message you can't copy.
- Spoken Hindi is spelt in Roman letters.
- Fewer recordings come back with no words.

## v3, 2026-12-31

- Speak a note in the chat page instead of typing it, in Hindi, English or both.

## v2, 2026-12-31

- Answer in a few words, such as "kal subah", and get the full reply in your style.

## v1, 2026-12-31

The first release.

- Draft replies in a local chat page or the terminal, for friends, family or work. Nothing is ever sent.
- Import example chats and review them one by one. Only approved ones are used, with personal details hidden.
- When only you know the answer, the draft asks you instead of guessing. If you've answered the same question before, it suggests that answer.
- Compare setups blind with `mini_me eval`.
