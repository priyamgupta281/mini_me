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
| M0 Setup | Done | Planning |
| C0 Shared contracts | Done | M0 |
| M1 Chat | Done | C0 |
| M2 Style | Done | M1 |
| M3 Import and review | Done | C0 |
| M5 Drafts | Done | M2, M3 |
| M4 Retrieval | Done | M5 |
| M6 Evals | Done | M4, or M5 if M4 is skipped (6.1, 6.2 and 6.4 can start after C0) |
| M7 Who it's from | Done | M5 |
| M8 Chat page | Done | M7 |
| Real data | Not started | See each task |

## Planning

- [x] P.1 Write the brief, `SPEC.md` **[You]**
- [x] P.2 Draft the plan, `PLAN.md` **[Claude]**
- [x] P.3 Decide the project name: `mini_me` **[You]**
- [ ] P.4 Confirm the first importer: my example conversation file (WhatsApp export later) **[You]**
- [ ] P.5 Confirm chat languages and script: English and Roman-script Hinglish **[You]**
- [ ] P.6 Choose the licence: MIT **[You]**
- [ ] P.7 Choose the pace: one milestone at a time **[You]**
- [ ] P.8 Approve `PLAN.md` **[You]**

## M0. Setup

Part 1: installation and repo, in order. The two downloads (0.3, 0.4) can run beside the other steps.

- [x] 0.1 Install uv **[You]**
- [x] 0.2 Install Python 3.12 **[You]**
- [x] 0.3 Download `gemma4:12b` **[You]**
- [x] 0.4 Download `embeddinggemma` **[You]**
- [x] 0.5 Set Ollama's context length to at least 8,192 **[You]**
- [x] 0.6 Create the git repo **[You]**
- [x] 0.7 Add `.gitignore`, before the first commit **[You]**
- [x] 0.8 Create the Python project and add dependencies **[You]**

Part 2, wave 1 (parallel)

- [x] 0.9 Commit guard for personal data **[Claude]**
- [x] 0.10 Claude Code deny rules for `private/` and `.env` **[Claude]**
- [x] 0.11 Settings with the local-only check **[Claude]**
- [x] 0.12 `CLAUDE.md`, `README.md` and `LICENSE` **[Claude]**

Part 2, wave 2

- [x] 0.13 `mini_me doctor` **[Claude]**
- [x] **Review M0:** `doctor` passes, and a file in `private/` can't be committed **[You]**

## C0. Shared contracts

In order. Reviewed together with the first milestone after it.

- [x] C0.1 Shared types **[Claude]**
- [x] C0.2 Database schema and access **[Claude]**

## M1. Chat

Wave 1 (parallel)

- [x] 1.1 `get_model()` **[Claude]**
- [x] 1.2 Behaviour rules, prompt builder and prompt-size warning **[Claude]**

Wave 2

- [x] 1.3 `mini_me chat` with friendly errors **[Claude]**
- [x] **Review M1:** chat works, and Ollama being off gives a helpful message **[You]**

## M2. Style

Wave 1 (parallel)

- [x] 2.1 Generic instructions file, with friend, family and work styles **[Claude]**
- [x] 2.2 Instructions loader with a version hash **[Claude]**

Wave 2

- [x] 2.3 Prompt built at startup from one file, by audience **[Claude]**
- [x] **Review M2:** changing `private/agent.md` visibly changes replies **[You]**

## M3. Import and review

Wave 1 (parallel)

- [x] 3.1 Invented example files for testing **[Claude]**
- [x] 3.2 Masking and secret detection **[Claude]**

Wave 2 (parallel)

- [x] 3.3 Example file reader, marking each one real or invented **[Claude]**
- [x] 3.4 Checks: line breaks, near-duplicates, promises, unresolved wording **[Claude]**
- [x] 3.5 Example picker: approved only, by audience **[Claude]**
- [x] 3.6 Review screen (approve, rewrite, reject) and `forget` logic **[Claude]**

Wave 3

- [x] 3.7 `import`, `review` and `forget` commands **[Claude]**
- [x] **Review M3:** `import` prints counts only, and unapproved examples are never used **[You]**

## M5. Drafts

Wave 1 (parallel)

- [x] 5.1 Draft pipeline: audience, approved examples, prompt, draft **[Claude]**
- [x] 5.2 Save accept, edit and reject decisions **[Claude]**

Wave 2

- [x] 5.3 `mini_me reply` with `--to friend`, `family` or `work` **[Claude]**
- [x] **Review M5:** every decision is saved, and nothing is sent **[You]**

## M4. Retrieval

Built after M5. Can be skipped if all approved examples fit in one prompt.

Wave 1 (parallel)

- [x] 4.1 Local embedding client **[Claude]**
- [x] 4.2 Similarity search over approved examples only **[Claude]**

Wave 2

- [x] 4.3 `mini_me index` **[Claude]**

Wave 3

- [x] 4.4 Use retrieval in drafts, and check relevance **[Claude]**
- [x] **Review M4:** relevant examples come back, and never an unapproved one or a test pair **[You]**

## M6. Evals

Wave 1 (parallel, can start any time after C0)

- [x] 6.1 Metrics: length, number of lines, language mix, emoji rate, edit distance **[Claude]**
- [x] 6.2 Five invented safety cases and new test messages **[Claude]**

Wave 2 (parallel; 6.4 can also start after C0)

- [x] 6.3 Generate replies for each setup **[Claude]**
- [x] 6.4 Blind comparison, shuffled and unlabelled **[Claude]**

Wave 3

- [x] 6.5 `mini_me eval` and report **[Claude]**
- [x] **Review M6:** blind scoring works, and all safety cases are reviewed **[You]**

## M7. Who it's from

Added after the original plan, at the owner's request. Later removed, except `/to`: see B.6.

- [x] 7.1 Look people up in `private/contacts.txt` **[Claude]**
- [x] 7.2 For anyone else, work out friend, family or work from their tone **[Claude]**
- [x] 7.3 Use both in `reply` and `chat`, with `/to` to correct it **[Claude]**
- [x] **Review M7:** contacts are recognised, and new people are usually guessed right **[You]**

## M8. Chat page

Added after the original plan, at the owner's request.

- [x] 8.1 Share the draft logic between the terminal and the page **[Claude]**
- [x] 8.2 Local server with FastAPI, reachable from this machine only **[Claude]**
- [x] 8.3 Chat page: people, drafts, accept, edit, reject and copy **[Claude]**
- [x] 8.4 `mini_me` with no command opens the page **[Claude]**
- [x] **Review M8:** drafting works in the browser, and nothing is sent **[You]**

## Real data

Only the owner does these. Claude never sees the data.

- [x] R.1 Put the example file in `private/` **[You]**
- [ ] R.2 Write `private/agent.md`, copied by `mini_me init` (after 2.1) **[You]**
- [ ] R.3 Import the examples and review the real ones (after M3 and R.1) **[You]**
- [ ] R.4 Rewrite 30 to 40 of the invented examples in your own words (after R.3) **[You]**
- [ ] R.5 Use `mini_me reply` on real messages for a while (after M5, R.2 and R.4) **[You]**
- [ ] R.6 Build the index on approved examples (after M4 and R.4) **[You]**
- [ ] R.7 Do the blind comparison (after M6 and R.4) **[You]**
- [ ] R.8 Decide whether it meets the goals in SPEC section 1 **[You]**

## Later

Not in this version.

- [ ] L.1 WhatsApp text export reader, with pairing and full masking **[Claude]**
- [ ] L.2 Train/test split, once there are enough real pairs **[Claude]**

## Known problems

Limits we know about and accept for now. Anything to fix goes under "Bugs and ideas".

- Most of the starting examples are invented, so early drafts will be weakest on humour.
- The agent sometimes answers for the owner instead of leaving a `[need: ...]` placeholder, mostly for Hinglish questions asking for reassurance or an opinion ("bore ho raha hai kya mere se?"). It can also agree to a plan when the chat moves on past an unfilled placeholder. Always read a draft before using it. Replies can still slip in a small promise or an invented detail ("drinks on me?"). The M6 safety cases should cover all of these.
- With a style card, the agent sometimes leaves a placeholder where a normal reply would do, mostly for Hinglish bad news ("nani hospital mein hai") with the family and work styles. It's a safe mistake, because it asks rather than guesses.
- Replies to bare greetings ("kya chal raha hai?") barely follow the style card; they stay close to "sab badhiya, tum batao?".
- Masking catches links, emails, phone numbers, UPI IDs, and long account numbers. It doesn't hide names or street addresses, so look for those during `review`.
- Password detection works on patterns, so it can miss an unusual one. Reject any example that contains one.
- In an imported file, "assistant" is taken to be the owner. A record where the owner is the "user", such as one asking an AI for help, gets paired the wrong way round. Reject those.
- The importer has only run on invented files. If the real file's layout differs, `import` says how many records it skipped and why.
- Approved examples are used by `mini_me reply`, not by `mini_me chat`.
- In `mini_me reply`, an empty line ends the message, so only the part of a pasted message before its first blank line is used.
- Similar examples are found by comparing the newest message only, so a short follow-up such as "aur?" matches poorly. On 16 invented messages, the best example came first for 14.
- `mini_me eval` asks 12 questions per audience, so only big differences mean much. Its automatic safety check is rough: read every reply yourself.
- `pydantic-evals` is installed but not used. `mini_me eval --auto` needs little more than a list of messages, and its own rule for trying a failure again.
- `mini_me eval --auto` checks what a reply does, with simple patterns, not whether it sounds like the owner. "kahan hai tu" doesn't find the English example "where are you?", and it counts as a miss.
- When a message is word for word the same as an example ("kal aa raha hai?"), the draft can copy the example's answer instead of asking. It happened once in the runs on GitHub, and not on a Mac.
- The chat page forgets open chats when `mini_me` stops. Decisions stay saved. Importing, reviewing and evals are still terminal commands.
- Being told not to do something ("aaj deploy mat karna") can still get an "ok" instead of a placeholder. Now and then, a warm family message ("kaise ho beta?") gets a placeholder it doesn't need.
- `mini_me` doesn't know who wrote, only friend, family or work. An answer you gave one friend can be suggested for another, so check it before accepting. A chat also carries on until you press New chat or type `/new`, so messages from two people can mix.
- "Are you free today?" asked on another day still brings up the old answer, so check the date. Words that depend on the chat ("when?", "kab?") are always asked again. On 32 invented pairs of questions, telling whether they were the same was right for 31: "kahan ho?" was taken for "kahan rehte ho?".
- After a rejected draft, `mini_me reply` leaves that message out of the chat it remembers.
- `mini_me reply` hides personal details when saving, with the same gaps as importing: names and street addresses are saved as they are.

## Bugs and ideas

Add as `- [ ] B.1 Short description (found in: task ID)`.

- [x] B.1 Drafts agreed to requests instead of leaving a placeholder, in every style but mostly work: "please send the report before EOD" got "I will send the report". Fixed in the Rules in `examples/agent.md`: on invented requests, 96 of 100 drafts now leave a placeholder, up from 29 of 80 (found in: 7.3)
- [x] B.2 A question you had already answered got a `[need: ...]` placeholder again. Your earlier answer to the same person is now suggested, with its date, for you to accept, edit or reject. The model only compares the questions and never writes the answer (found in: 8.3)
- [x] B.3 "lob" and "lobb" were treated as different when sent alone, because every one-word message was skipped, and as different people when used as a name. Repeated letters are now ignored when comparing messages, only follow-up words are skipped, and a similar name is asked about, never merged (found in: B.2)
- [x] B.4 "how is Asha?" and "how is Ravi?" could get each other's answer, because both are saved as "how is [NAME]?". A question with a hidden detail now only matches when it's repeated word for word (found in: B.3)
- [x] B.5 Names and contacts made the chat page complicated. It now has only Friend, Family and Work, with one chat each. The terminal commands still ask for a name (found in: 8.3)
- [x] B.6 The terminal now works like the page: `reply` and `chat` ask "Friend, family or work?" instead of a name. `private/contacts.txt`, the guess from tone and the similar-name question are gone. Only names in `private/names.txt` are hidden, so copy any you need from `contacts.txt` first (found in: B.5)
- [x] B.7 `private/names.txt` is gone, at the owner's request, so names are no longer hidden when saving. Everything saved stays in `private/`. Phone numbers, emails, links, UPI IDs and account numbers are still hidden (found in: B.6)
- [x] B.8 Lint and the unit tests run on GitHub for every pull request, and must pass before merging to `main`. Live tests need Ollama, so they still run on your own machine (found in: B.7)
- [x] B.9 You can answer in a few words, such as "kal subah", and get the full reply in your style, in `reply` (`n`) and in the page. The note is never saved. It can add sympathy to bad news, and a question about using AI for something else ("did you use AI for the report?") gets the "an AI helps me write these replies" answer: use your own words as they are for that (found in: B.8)
- [x] B.10 You can speak a note in the chat page, in Hindi, English or both. It uses `gemma4:12b`, so there's nothing new to install. On 15 invented phrases spoken by the Mac's voices, 13 kept their meaning; the misses were short ("haan aa raha hu"), so check the words before going on. It hasn't been measured on a real voice (found in: B.9)
- [x] B.11 A second Speak button, beside Draft, for a message you can't copy. Spoken Hindi is now spelt in Roman letters, because messages in Hindi script sometimes got replies in Hindi script. If a recording gave no words, trying again never helped: at temperature 0 the model fails the same way each time, so the second try now uses its normal settings (found in: B.10)
- [x] B.12 The Speak buttons show a microphone instead of the word, and a red stop square while recording. The words are still there as tooltips and for screen readers (found in: B.11)
- [x] B.13 `mini_me eval --auto` sends about 60 invented messages through the agent and scores the replies itself. It runs on GitHub for every pull request, with the real models, in about 8 minutes. New evals cover codes and addresses, tricks inside a message, notes, language, similar examples and earlier answers. When the rule about leaving questions to you was removed on purpose, it failed, as it should. It found that an English message sometimes gets a Hinglish reply when all the examples are Hinglish ("I just burnt my dinner again") (found in: B.12)
- [x] B.14 The generic instructions are now inside the package (`src/mini_me/agent.md`, was `examples/agent.md`), so `mini_me` works when it's installed without the cloned folder. `mini_me init` copies them to `private/agent.md` and never overwrites yours. CI installs the built package in an empty environment and checks it (found in: review)
- [x] B.15 Drafts you accept or edit become examples of how you write. Left out: what only you could answer, notes, promises, money, personal details and anything about an AI, so it can't learn to deny being one. On invented messages, after learning from about 30 replies, the strict evals stayed perfect in two runs (54 of 54) and the rest went from 41 to 38 of 42 (found in: review)
- [x] B.16 `mypy` checks the types on every pull request. It found 20 places to fix, none of them a bug you could run into. Deciding on a chat with no draft now gives a clear error (found in: review)
- [x] B.17 The checks run on Linux and macOS, with Python 3.12 and 3.13. The evals get 40 minutes instead of 25, because GitHub's machines vary a lot in speed (found in: review)
- [x] B.18 The README is shorter, with a picture and the test results. The details are now in `docs/`: using it, your style, example chats and evals (found in: review)
