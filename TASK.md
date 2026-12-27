# Task tracker

What's done and what's next. [PLAN.md](PLAN.md) has the details behind each task ID: files, dependencies and how to verify. [SPEC.md](SPEC.md) has the full brief.

## How to use this file

- `[ ]` to do, `[x]` done. For work under way, add **(in progress)** to the line. If stuck, add **(blocked: reason)**.
- Tick a task only when its tests pass, or you've checked the result yourself. Update this file in the same commit as the work. For parallel tasks, tick them when their branches are merged.
- Tick a milestone's **Review** line only when the owner approves it. The next milestone starts after that.
- **[You]** means the project owner does it. **[Claude]** means Claude can build it when asked.
- Tasks in the same **wave** can run in parallel. Waves run in order.
- New work or bugs go under "Bugs and ideas" at the bottom.

## Overview

| Milestone | Status | Waits for |
|---|---|---|
| Planning | In progress | |
| M0 Setup | Not started | Planning |
| C0 Shared contracts | Not started | M0 |
| M1 Chat | Not started | C0 |
| M2 Style | Not started | M1 |
| M3 Import | Not started | C0 |
| M4 Retrieval | Not started | M3 |
| M5 Drafts | Not started | M2, M4 |
| M6 Evals | Not started | M5 (6.1, 6.2 and 6.4 can start after C0) |
| Real data | Not started | See each task |

## Planning

- [x] P.1 Write the brief, `SPEC.md` **[You]**
- [x] P.2 Draft the plan, `PLAN.md` **[Claude]**
- [x] P.3 Decide the project name: `mini_me` **[You]**
- [ ] P.4 Confirm the first importer: WhatsApp, one-to-one chats **[You]**
- [ ] P.5 Confirm chat languages and script: English and Roman-script Hinglish **[You]**
- [ ] P.6 Choose the licence: MIT **[You]**
- [ ] P.7 Choose the pace: one milestone at a time **[You]**
- [ ] P.8 Approve `PLAN.md` **[You]**

## M0. Setup

Part 1: installation and repo, in order. The two downloads (0.3, 0.4) can run beside the other steps.

- [ ] 0.1 Install uv **[You]**
- [ ] 0.2 Install Python 3.12 **[You]**
- [ ] 0.3 Download `gemma4:12b` **[You]**
- [ ] 0.4 Download `embeddinggemma` **[You]**
- [ ] 0.5 Set Ollama's context length to at least 8,192 **[You]**
- [ ] 0.6 Create the git repo **[You]**
- [ ] 0.7 Add `.gitignore`, before the first commit **[You]**
- [ ] 0.8 Create the Python project and add dependencies **[You]**

Part 2, wave 1 (parallel)

- [ ] 0.9 Commit guard for personal data **[Claude]**
- [ ] 0.10 Claude Code deny rules for `private/` and `.env` **[Claude]**
- [ ] 0.11 Settings with the local-only check **[Claude]**
- [ ] 0.12 `CLAUDE.md`, `README.md` and `LICENSE` **[Claude]**

Part 2, wave 2

- [ ] 0.13 `mini_me doctor` **[Claude]**
- [ ] **Review M0:** `doctor` passes, and a file in `private/` can't be committed **[You]**

## C0. Shared contracts

In order. Reviewed together with the first milestone after it.

- [ ] C0.1 Shared types **[Claude]**
- [ ] C0.2 Database schema and access **[Claude]**

## M1. Chat

Wave 1 (parallel)

- [ ] 1.1 `get_model()` **[Claude]**
- [ ] 1.2 Behaviour rules, prompt builder and prompt-size warning **[Claude]**

Wave 2

- [ ] 1.3 `mini_me chat` with friendly errors **[Claude]**
- [ ] **Review M1:** chat works, and Ollama being off gives a helpful message **[You]**

## M2. Style

Wave 1 (parallel)

- [ ] 2.1 Style card template and invented persona **[Claude]**
- [ ] 2.2 Style card loader with a version hash **[Claude]**

Wave 2

- [ ] 2.3 Style card and fixed examples in the prompt **[Claude]**
- [ ] **Review M2:** changing the style card visibly changes replies **[You]**

## M3. Import

Wave 1 (parallel)

- [ ] 3.1 Invented chat fixtures **[Claude]**
- [ ] 3.2 Masking and secret detection **[Claude]**

Wave 2 (parallel)

- [ ] 3.3 WhatsApp parser **[Claude]**
- [ ] 3.4 Filtering, merging, pairing and near-duplicate cap **[Claude]**
- [ ] 3.5 Train/test split by time period **[Claude]**
- [ ] 3.6 Review screen and `forget` logic **[Claude]**

Wave 3

- [ ] 3.7 `import`, `review` and `forget` commands **[Claude]**
- [ ] **Review M3:** fixtures parse correctly, and `import` prints counts only **[You]**

## M4. Retrieval

Wave 1 (parallel)

- [ ] 4.1 Local embedding client **[Claude]**
- [ ] 4.2 Similarity search over `train` pairs only **[Claude]**

Wave 2

- [ ] 4.3 `mini_me index` **[Claude]**

Wave 3

- [ ] 4.4 Relevance check on fixture queries **[Claude]**
- [ ] **Review M4:** relevant examples come back, and never a test pair **[You]**

## M5. Drafts

Wave 1 (parallel)

- [ ] 5.1 Draft pipeline: embed, retrieve, prompt, draft **[Claude]**
- [ ] 5.2 Save accept, edit and reject decisions **[Claude]**

Wave 2

- [ ] 5.3 `mini_me reply` **[Claude]**
- [ ] **Review M5:** every decision is saved, and nothing is sent **[You]**

## M6. Evals

Wave 1 (parallel, can start any time after C0)

- [ ] 6.1 Metrics: length, language mix, emoji rate, edit distance **[Claude]**
- [ ] 6.2 Five invented safety cases **[Claude]**

Wave 2 (parallel; 6.4 can also start after C0)

- [ ] 6.3 Generate replies for the three setups **[Claude]**
- [ ] 6.4 Blind comparison, shuffled and unlabelled **[Claude]**

Wave 3

- [ ] 6.5 `mini_me eval` and report **[Claude]**
- [ ] **Review M6:** blind scoring works, and all safety cases are reviewed **[You]**

## Real data

Only the owner does these. Claude never sees the data.

- [ ] R.1 Export chats into `private/` (after 0.7) **[You]**
- [ ] R.2 Write `private/style.md` from the template (after 2.1) **[You]**
- [ ] R.3 Import real chats, then review the masking (after M3 and R.1) **[You]**
- [ ] R.4 Build the index on real pairs (after M4 and R.3) **[You]**
- [ ] R.5 Use `mini_me reply` on real messages for a while (after M5, R.2 and R.4) **[You]**
- [ ] R.6 Do the blind comparison on real pairs (after M6 and R.4) **[You]**
- [ ] R.7 Decide whether it meets the goals in SPEC section 1 **[You]**

## Known problems

Limits we know about and accept for now. Anything to fix goes under "Bugs and ideas".

- None yet.

## Bugs and ideas

Add as `- [ ] B.1 Short description (found in: task ID)`.
