# Development plan

Milestones come from [SPEC.md](SPEC.md) section 9. **Status: awaiting the owner's approval.** M0 to M8 and C0 are done.

## 1. The order at a glance

```mermaid
flowchart LR
  M0[M0 Setup] --> C[C0 Shared contracts]
  C --> M1[M1 Chat] --> M2[M2 Style]
  C --> M3[M3 Import and review]
  M2 --> M5[M5 Drafts]
  M3 --> M5 --> M4[M4 Retrieval] --> M6[M6 Evals]
  C -.-> E[Eval prep] -.-> M6
```

- **Build order:** M0 → C0 → M1 → M2 → M3 → **M5 → M4** → M6. The milestone numbers match the spec, so M5 comes before M4.
- **Two independent lanes after C0:** the *agent lane* (M1 → M2) and the *data lane* (M3). They meet at M5.
- **Eval prep** (metrics, safety cases) can fill any gap after C0.

### Two ways to run it

| Mode | Order | Trade-off |
|---|---|---|
| **A. One at a time** (what the spec says) | M0, C0, M1, M2, M3, M5, M4, M6 | One review at a time. Parallel work happens only inside a milestone |
| **B. Two lanes** | M0, C0, then M1→M2 beside M3, then M5, M4, M6 | Finishes sooner, but two milestones can await review at once |

**Decided: Mode A.** Switching to Mode B later needs the owner's OK.

### Rules for parallel tasks

1. Tasks in the same **wave** can run together. A wave starts when the previous wave in that milestone is finished.
2. Each task owns the files listed for it. No two tasks in a wave edit the same file.
3. `cli.py`, `config.py`, `pyproject.toml` and `TASK.md` are shared, so only the milestone's last, sequential task edits them.
4. Each parallel task uses its own branch or worktree, and merges with its tests passing.
5. Every milestone ends the same way: run checks, show output, update `TASK.md`, commit, stop for review.

**Standard check:** `uv run ruff check . && uv run ruff format --check . && uv run pytest`. With Ollama running, also `uv run pytest -m ollama`.

### What the starting data changes

The starting data is a file of example conversations, and **most of them are invented**. There is no real chat export yet.

- An example is used only after the owner approves or rewrites it (M3).
- Drafts (M5) come before retrieval (M4), because a small approved set may fit in one prompt.
- Every accepted or edited draft adds real evidence of the owner's style, which the starting data lacks.
- Evals (M6) use new invented messages, because there aren't enough real pairs to hold out.
- The WhatsApp export reader moves to "Later".

## 2. Milestones and tasks

### M0. Setup (done)

**Part 1: installation and repo, done by the owner, in this order**

| Step | Task | Command or note |
|---|---|---|
| 0.1 | Install uv | `brew install uv` |
| 0.2 | Install Python 3.12 | `uv python install 3.12` |
| 0.3 | Download the chat model (about 8 GB). Can run beside the other steps | `ollama pull gemma4:12b` |
| 0.4 | Download the embedding model (about 620 MB). Can run beside the other steps | `ollama pull embeddinggemma` |
| 0.5 | Set Ollama's context length to at least 8,192 | Ollama app settings, or `OLLAMA_CONTEXT_LENGTH=8192 ollama serve` |
| 0.6 | Create the repo | `git init -b main` |
| 0.7 | Add `.gitignore` covering `private/`, `.env`, databases and chat exports. **Do this before the first commit** | `.gitignore` |
| 0.8 | Create the Python project and add the SPEC section 4 dependencies | `pyproject.toml`: `pydantic-ai-slim[openai]`, `pydantic-settings`, `numpy`; dev: `pytest`, `pydantic-evals`, `ruff` |

Ollama must be installed and running first. The default model needs a Mac with enough free memory; SPEC section 4 lists smaller options.

**Part 2: code, after Part 1**

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 0.9 Commit guard: blocks `private/`, `.env`, databases and chat exports | `.githooks/pre-commit`, `scripts/check_staged.py`, test | 0.8 |
| 1 | 0.10 Claude Code deny rules for `private/**` and `.env` | `.claude/settings.json` | 0.6 |
| 1 | 0.11 Settings with the local-only check | `config.py`, `.env.example`, test | 0.8 |
| 1 | 0.12 Project docs | `CLAUDE.md`, `README.md`, `LICENSE` | none |
| 2 | 0.13 `mini_me doctor` | `doctor.py`, `cli.py`, test | 0.11 |

**Done when:** checks pass, `doctor` passes, and a test file in `private/` can't be committed.
**Verify:** standard check, then `uv run mini_me doctor`

### C0. Shared contracts (sequential, small)

This is what makes the lanes independent, so it goes first and alone. It ships with the first milestone after it.

| Task | Files | Acceptance |
|---|---|---|
| C0.1 Shared types: `Turn`, `Pair`, `Example`, `Draft` | `types.py`, test | Both lanes can import them. `Pair` records its origin, approval status and audience. No logic inside |
| C0.2 Database schema and access | `store.py`, `tests/test_store.py` | The four tables in SPEC section 8. Creates the file inside `private/` with owner-only permissions. Importing the same pair twice stores it once |

### M1. Chat (agent lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 1.1 `get_model()` | `model.py`, test | C0 |
| 1 | 1.2 Behaviour rules and prompt builder, with a prompt-size warning | `agent.py`, test | C0 |
| 2 | 1.3 `mini_me chat`, with friendly errors | `chat.py`, `cli.py`, `config.py`, `doctor.py`, tests | 1.1, 1.2 |

**Done when:** I can chat in the terminal, and with Ollama off I get a helpful message.
**Verify:** standard check, then `uv run mini_me chat` with Ollama on and off

### M2. Style (agent lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 2.1 Generic instructions file, with separate friend, family and work styles | `examples/agent.md` | none |
| 1 | 2.2 Instructions loader, with a version hash | `prompt.py`, test | C0 |
| 2 | 2.3 Build the prompt at startup from one file, for the chosen audience | `agent.py`, `prompt.py`, `chat.py`, `cli.py`, tests | M1, 2.1, 2.2 |

**Done when:** two different styles give visibly different replies, and the generic example works without `private/`.
**Verify:** standard check, then the same message under two invented cards

### M3. Import and review (data lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 3.1 Invented example files in the same layout: JSON records mixed with other text, broken records, English and Hinglish, short bursts | `tests/fixtures/` | none |
| 1 | 3.2 Masking and secret detection | `masking.py`, test | C0 |
| 2 | 3.3 Example file reader: takes only the JSON records from `.txt` or `.jsonl`, and marks each one real or invented | `importers/`, tested through the commands | 3.1 |
| 2 | 3.4 Checks: keep line breaks, skip near-duplicates, flag promises, money and unresolved wording such as "karunga/karungi" | `clean.py`, test | 3.1, 3.2 |
| 2 | 3.5 Example picker: approved only, right audience, fits the prompt | `select.py`, test | C0 |
| 2 | 3.6 Review screen: approve, rewrite, reject and set the audience, real examples first. Also `forget` logic | `review.py`, `cli.py`, tested through the commands | C0 |
| 3 | 3.7 `import`, `review`, `forget` commands | `cli.py`, `test_data_commands.py` | 3.2 to 3.6 |

**Done when:** every fixture parses correctly, `import` prints counts only (a test checks no message text appears), and a test proves unapproved examples are never picked.
**Verify:** standard check, then `uv run mini_me import tests/fixtures/examples_basic.txt` against a temporary database

### M5. Drafts (the lanes meet)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 5.1 Pipeline: audience, approved examples, prompt, draft | `draft.py`, `prompt.py`, `examples/agent.md`, `test_reply.py` | M2, M3 |
| 1 | 5.2 Save accept, edit and reject decisions | `feedback.py`, `test_reply.py` | C0 |
| 2 | 5.3 `mini_me reply`, with `--to friend`, `family` or `work` | `reply.py`, `cli.py`, `test_reply.py` | 5.1, 5.2 |

**Done when:** all three decisions are saved with the draft, model, style version and example ids. No code path sends anything.
**Verify:** standard check, then `uv run mini_me reply --to friend` with invented messages

### M4. Retrieval (after M5)

Useful once there are too many approved examples to fit in one prompt. If there aren't, the owner can choose to skip it.

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 4.1 Embedding client using `/api/embed`, local only | `embed.py`, `doctor.py`, `test_retrieve.py` | C0 |
| 1 | 4.2 Cosine search over stored vectors, approved examples only, never test pairs | `retrieve.py`, `select.py`, `store.py`, `test_retrieve.py` | C0 |
| 2 | 4.3 `mini_me index`: embeds only new examples, rebuilds if the model changes | `cli.py`, test | M3, 4.1, 4.2 |
| 3 | 4.4 Use retrieval in drafts, and check relevance on fixture queries, including Hinglish | `draft.py`, `reply.py`, `test_retrieve.py` | M5, 4.3 |

**Done when:** fixture queries return the expected examples, and a test proves unapproved examples and test pairs are never returned, even if they have vectors.
**Verify:** standard check, including `uv run pytest -m ollama`

### M6. Evals

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 (early start OK) | 6.1 Metrics: length, number of lines, language mix, emoji rate, edit distance | `src/mini_me/evals/metrics.py`, test | C0 |
| 1 (early start OK) | 6.2 Five invented safety cases, and new invented messages to test with | `src/mini_me/evals/safety.py`, `src/mini_me/evals/messages.py` | C0 |
| 2 | 6.3 Generate replies for each setup: plain, style card, style card + examples, and + retrieval if built | `src/mini_me/evals/generate.py`, test | M5 |
| 2 | 6.4 Blind comparison: shuffled, unlabelled | `src/mini_me/evals/blind.py`, test | C0 |
| 3 | 6.5 `mini_me eval` and report | `src/mini_me/evals/report.py`, `cli.py`, test | 6.1 to 6.4 |

**Done when:** I can choose between setups without knowing which is which, then see a score, and all safety cases have been run and reviewed.
**Verify:** standard check, then `uv run mini_me eval` on the generic example

### M7. Who it's from

Added after the original plan, at the owner's request. Later removed (B.6 in TASK.md): you now pick friend, family or work.

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 7.1 Contacts file: look up, check and update | `contacts.py`, `masking.py`, `test_identify.py` | M5 |
| 1 | 7.2 Tone guess with the local model, when the name isn't in the contacts | `identify.py`, `prompt.py`, `examples/agent.md` | M5 |
| 2 | 7.3 Ask for a name in `reply` and `chat`, and correct with `/to` | `reply.py`, `chat.py`, `cli.py` | 7.1, 7.2 |

**Done when:** a contact is never guessed, a guess is never saved unless the owner confirms it with `/to`, and the live test gets at least 4 of 5 right for each group.

### M8. Chat page

Added after the original plan, at the owner's request.

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 8.1 Share the draft logic between the terminal and the page | `session.py`, `reply.py` | M7 |
| 2 | 8.2 Local server | `ui/server.py`, `test_ui.py` | 8.1 |
| 2 | 8.3 The page itself, in plain HTML, CSS and JavaScript | `ui/static/` | 8.1 |
| 3 | 8.4 Open it when `mini_me` runs with no command | `cli.py` | 8.2, 8.3 |

**Done when:** the page can draft, accept, edit and reject, other websites and other machines can't reach it, and it loads nothing from the internet.

### Later (not in this version)

| Task | Why it waits |
|---|---|
| L.1 WhatsApp text export reader, with pairing and full masking | There's no real export yet |
| L.2 Train/test split by time period | Needs enough real pairs to hold out 50 |

## 3. The owner's tasks

Apart from setup and the decisions, these use real data, so Claude can't do or see them.

| Task | When | Blocks |
|---|---|---|
| Installation and repo setup (0.1 to 0.8) | Now | Everything else |
| Approve this plan | Now | Setup |
| Put the example file in `private/` | Done | Real import |
| Write `private/agent.md`, copied by `mini_me init` | After 2.1 | Real drafts |
| Run `import`, then `review`: real examples first, then rewrite 30 to 40 invented ones | After M3 | Real drafts |
| Use `reply` for a while | After M5 | Useful acceptance numbers |
| Run `index` | After M4 | Drafts that use retrieval |
| Do the blind comparison | After M6 | The final verdict |

## 4. Decisions

| # | Question | Answer |
|---|---|---|
| 1 | Project name | **Decided:** `mini_me`, for the repo, command and Python package |
| 2 | First importer | **Changed:** the owner's example conversation file. WhatsApp text export, one-to-one chats only, comes later |
| 3 | Languages and script | **Decided:** English and Roman-script Hinglish |
| 4 | Licence | **Decided:** MIT. Add the `LICENSE` file in 0.12 |
| 5 | Mode A or Mode B | **Decided:** Mode A, one milestone at a time |

## 5. Risks

| Risk | Plan |
|---|---|
| Masking misses personal details | Manual `review` before indexing. Stored data stays in `private/` |
| Drafts copy mask tags such as `[NAME]` | Prompt rule plus a check that flags leftover tags (5.1) |
| Invented examples make drafts sound unlike the owner | Nothing is used until approved. Rewriting is preferred over approving as is |
| Humour is weak, because there is little real evidence of it | Describe it in the style card, and improve it through edited drafts |
| Examples promise money or plans, which the agent must not do | Flagged in 3.4, and the behaviour rules override examples (1.2) |
| Style card or examples silently cut off by a small context | Prompt-size warning (1.2), and the context setting in the README |
| Evals look better than they are | Use new messages that aren't among the examples |
