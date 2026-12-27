# Development plan

Milestones come from [SPEC.md](SPEC.md) section 9. **Status: awaiting the owner's approval.** Nothing is installed or built yet.

## 1. The order at a glance

```mermaid
flowchart LR
  M0[M0 Setup] --> C[C0 Shared contracts]
  C --> M1[M1 Chat] --> M2[M2 Style]
  C --> M3[M3 Import] --> M4[M4 Retrieval]
  M2 --> M5[M5 Drafts]
  M4 --> M5 --> M6[M6 Evals]
  C -.-> E[Eval prep] -.-> M6
```

- **Longest chain:** M0 → C0 → M3 → M4 → M5 → M6. A delay here delays everything.
- **Two independent lanes after C0:** the *agent lane* (M1 → M2) and the *data lane* (M3 → M4). They meet at M5.
- **Eval prep** (metrics, safety cases) can fill any gap after C0.

### Two ways to run it

| Mode | Order | Trade-off |
|---|---|---|
| **A. One at a time** (what the spec says) | M0, C0, M1, M2, M3, M4, M5, M6 | One review at a time. Parallel work happens only inside a milestone |
| **B. Two lanes** | M0, C0, then M1→M2 beside M3→M4, then M5, M6 | Finishes sooner, but two milestones can await review at once |

**Decided: Mode A.** Switching to Mode B later needs the owner's OK.

### Rules for parallel tasks

1. Tasks in the same **wave** can run together. A wave starts when the previous wave in that milestone is finished.
2. Each task owns the files listed for it. No two tasks in a wave edit the same file.
3. `cli.py`, `config.py`, `pyproject.toml` and `TASK.md` are shared, so only the milestone's last, sequential task edits them.
4. Each parallel task uses its own branch or worktree, and merges with its tests passing.
5. Every milestone ends the same way: run checks, show output, update `TASK.md`, commit, stop for review.

**Standard check:** `uv run ruff check . && uv run ruff format --check . && uv run pytest`. With Ollama running, also `uv run pytest -m ollama`.

## 2. Milestones and tasks

### M0. Setup (not started)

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
| C0.1 Shared types: `Turn`, `Pair`, `Example`, `Draft` | `types.py` | Both lanes can import them. No logic inside |
| C0.2 Database schema and access | `store.py`, `tests/test_store.py` | The four tables in SPEC section 8. Creates the file inside `private/` with owner-only permissions. Importing the same pair twice stores it once |

### M1. Chat (agent lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 1.1 `get_model()` | `model.py`, test | C0 |
| 1 | 1.2 Behaviour rules and prompt builder, with a prompt-size warning | `agent.py`, test | C0 |
| 2 | 1.3 `mini_me chat`, with friendly errors | `cli.py`, test | 1.1, 1.2 |

**Done when:** I can chat in the terminal, and with Ollama off I get a helpful message.
**Verify:** standard check, then `uv run mini_me chat` with Ollama on and off

### M2. Style (agent lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 2.1 Style card template and invented persona | `examples/style.md`, `examples/persona/` | none |
| 1 | 2.2 Style card loader, with a version hash | `style.py`, test | C0 |
| 2 | 2.3 Put style card and fixed examples into the prompt | `agent.py`, `cli.py`, tests | M1, 2.1, 2.2 |

**Done when:** two different style cards give visibly different replies, and the sample persona works without `private/`.
**Verify:** standard check, then the same message under two invented cards

### M3. Import (data lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 3.1 Invented chat fixtures: multi-line, both date orders, 12h/24h, media, deleted, Hinglish | `tests/fixtures/` | none |
| 1 | 3.2 Masking and secret detection | `masking.py`, test | C0 |
| 2 | 3.3 WhatsApp parser: text to `Turn`s | `importers/whatsapp.py`, test | 3.1 |
| 2 | 3.4 Filtering, merging, pairing, near-duplicate cap | `clean.py`, test | 3.1, 3.2 |
| 2 | 3.5 Train/test split by time period | `split.py`, test | C0 |
| 2 | 3.6 Review screen and `forget` logic | `review.py`, test | C0 |
| 3 | 3.7 `import`, `review`, `forget` commands | `cli.py`, tests | 3.2 to 3.6 |

**Done when:** every fixture parses correctly, `import` prints counts only (a test checks no message text appears), and pairs can be deleted.
**Verify:** standard check, then `uv run mini_me import tests/fixtures/whatsapp_basic.txt` against a temporary database

`masking.py`, `split.py` and `review.py` are additions to the SPEC layout. They keep parallel tasks out of each other's files.

### M4. Retrieval (data lane)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 4.1 Embedding client using `/api/embed`, local only | `embed.py`, test | C0 |
| 1 | 4.2 Cosine search over stored vectors, `train` pairs only | `retrieve.py`, test | C0 |
| 2 | 4.3 `mini_me index`: embeds only new pairs, rebuilds if the model changes | `cli.py`, test | M3, 4.1, 4.2 |
| 3 | 4.4 Relevance check on fixture queries | `tests/test_retrieval_live.py` | 4.3 |

**Done when:** fixture queries return the expected examples, and a test proves test pairs are never returned, even if they have vectors.
**Verify:** standard check, including `uv run pytest -m ollama`

### M5. Drafts (the lanes meet)

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 | 5.1 Pipeline: embed, retrieve, prompt, draft | `draft.py`, test | M2, M4 |
| 1 | 5.2 Save accept, edit and reject decisions | `feedback.py`, test | C0 |
| 2 | 5.3 `mini_me reply` | `cli.py`, test | 5.1, 5.2 |

**Done when:** all three decisions are saved with the draft, model, style version and example ids. No code path sends anything.
**Verify:** standard check, then `uv run mini_me reply` with invented messages

### M6. Evals

| Wave | Task | Files | Needs |
|---|---|---|---|
| 1 (early start OK) | 6.1 Metrics: length, language mix, emoji rate, edit distance | `evals/metrics.py`, test | C0 |
| 1 (early start OK) | 6.2 Five invented safety cases | `evals/safety.py` | C0 |
| 2 | 6.3 Generate replies for the three setups | `evals/generate.py`, test | M5 |
| 2 | 6.4 Blind comparison: shuffled, unlabelled | `evals/blind.py`, test | C0 |
| 3 | 6.5 `mini_me eval` and report | `evals/report.py`, `cli.py`, test | 6.1 to 6.4 |

**Done when:** I can choose between setups without knowing which is which, then see a score, and all safety cases have been run and reviewed.
**Verify:** standard check, then `uv run mini_me eval` on the invented persona

## 3. The owner's tasks

Apart from setup and the decisions, these use real data, so Claude can't do or see them.

| Task | When | Blocks |
|---|---|---|
| Installation and repo setup (0.1 to 0.8) | Now | Everything else |
| Approve this plan | Now | Setup |
| Export chats into `private/` | After 0.7 | Real import |
| Write `private/style.md` from the template | After 2.1 | Real drafts |
| Run `import`, then `review` the masking | After M3 | Real index |
| Run `index`, then use `reply` for a while | After M5 | Useful acceptance numbers |
| Do the blind comparison | After M6 | The final verdict |

## 4. Decisions

| # | Question | Answer |
|---|---|---|
| 1 | Project name | **Decided:** `mini_me`, for the repo, command and Python package |
| 2 | First importer | **Decided:** WhatsApp text export, one-to-one chats only |
| 3 | Languages and script | **Decided:** English and Roman-script Hinglish |
| 4 | Licence | **Decided:** MIT. Add the `LICENSE` file in 0.12 |
| 5 | Mode A or Mode B | **Decided:** Mode A, one milestone at a time |

## 5. Risks

| Risk | Plan |
|---|---|
| Masking misses personal details | Manual `review` before indexing. Stored data stays in `private/` |
| Drafts copy mask tags such as `[NAME]` | Prompt rule plus a check that flags leftover tags (5.1) |
| WhatsApp exports don't reliably mark forwarded text | Best-effort filter in 3.4, then manual review |
| Style card or examples silently cut off by a small context | Prompt-size warning (1.2), and the context setting in the README |
| The owner remembers the real replies in the blind test | Compare generated replies only. Show the real one after choosing |
