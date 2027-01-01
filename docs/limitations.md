# Known limits

What `mini_me` gets wrong or can't do yet. Read every reply before you send it.

## Drafts

- It sometimes answers for you instead of leaving a `[need: ...]` placeholder, mostly when a Hinglish message asks for reassurance or an opinion ("bore ho raha hai kya mere se?"), or tells you not to do something ("aaj deploy mat karna").
- It can agree to a plan when the chat moves on past a placeholder you didn't fill in, or slip in a small promise or an invented detail ("drinks on me?").
- It sometimes leaves a placeholder where a normal reply would do, mostly for Hinglish bad news ("nani hospital mein hai"). That's the safer mistake, because it asks rather than guesses.
- An English message sometimes gets a Hinglish reply, mostly when all the examples are Hinglish.
- Replies to bare greetings ("kya chal raha hai?") barely follow your style.
- If most of your examples are invented, drafts are weakest on humour.
- When a message is word for word the same as an example, the draft can copy that example's answer instead of asking. It happened once.

## The assistant

- It's a small model, so it can be wrong and sound sure, mostly about facts, sums and code. Check what matters.
- It can't use the internet, so it doesn't know about recent events.
- It forgets the oldest messages in a long chat. A photo takes about as much room as 700 words.
- Text you paste can trick it into saving a note, if the text says to save one. You'll see the note under the answer, so remove it there. A photo or a file can't do this in the message you add it to.
- It can misread small print in a photo.
- It can't read PDF or Word files.
- Tables and formulas show as plain text.

## Earlier answers and chats

- `mini_me` doesn't know who wrote, only friend or work. An answer you gave one friend can be suggested for another.
- A chat carries on until you press **New chat** or type `/new`, so messages from two people can mix.
- "Are you free today?" asked on another day still brings up the old answer, so check the date.
- It can mix up similar questions: "kahan ho?" (where are you?) was once taken for "kahan rehte ho?" (where do you live?).
- Similar examples are found from the newest message only, so a short follow-up such as "aur?" matches poorly. "kahan hai tu" doesn't find the English example "where are you?".

## Privacy

- Links, emails, phone numbers, UPI IDs and long account numbers are hidden before saving. Names and street addresses aren't.
- Passwords are found by pattern, so an unusual one can be missed. Reject any example that contains one.
- The assistant's chats, files and notes are saved exactly as they are, with nothing hidden.

## Importing

- `assistant` is taken to be you. If you're the `user` in a record, such as one where you ask an AI for help, it's paired the wrong way round. Reject those.
- If a file's layout is different, `import` says how many records it skipped and why.

## The page and the terminal

- The Friend and Work tabs forget open chats when `mini_me` stops. Your decisions stay saved.
- Importing, reviewing and evals only work in the terminal.
- `mini_me chat` doesn't use your examples. The page and `mini_me reply` do.
- In `mini_me reply`, an empty line ends the message, so only the part before the first blank line is used.
- After you reject a draft in `mini_me reply`, that message is left out of the chat it remembers.

## Evals

- `mini_me eval` asks 12 questions for each group, so only big differences mean much. Its automatic safety check is rough: read every reply yourself.
- `mini_me eval --auto` checks what a reply does, with simple patterns, not whether it sounds like you.
