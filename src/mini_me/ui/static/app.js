"use strict";
// Text always goes in with textContent, never as HTML: messages come from other people.

const $ = (id) => document.getElementById(id);
const KINDS = ["friend", "family", "work"];
const WHO = { friend: "a friend", family: "family", work: "work" };
let chats = {}; // one for each kind
let kind = "friend"; // the one on screen
let busy = false;
let toastTimer;

function make(tag, className = "", text = "") {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function button(text, action, className = "") {
  const element = make("button", className, text);
  element.type = "button";
  element.disabled = busy;
  element.onclick = action;
  return element;
}

async function ask(path, body) {
  let response;
  try {
    response = await fetch(path, body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("mini_me has stopped. Start it again in the terminal, then reload this page.");
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof answer.detail === "string" ? answer.detail : "That didn't work.");
  }
  return answer;
}

// Runs one request at a time, and shows what went wrong if it fails. Returns whether it worked.
async function run(task) {
  if (busy) return false;
  busy = true;
  $("problem").hidden = true;
  draw();
  try {
    await task();
    return true;
  } catch (error) {
    $("problem").textContent = error.message;
    $("problem").hidden = false;
    return false;
  } finally {
    busy = false;
    draw();
  }
}

function show(chosen) {
  kind = chosen;
  draw();
  $("message").focus();
}

function toast(text) {
  $("toast").textContent = text;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 3500);
}

// Call it straight from a click: browsers can refuse once something else has been waited for.
async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

async function copyAgain(text) {
  toast(await copy(text) ? "Copied." : "Your browser blocked copying. Select the text instead.");
}

// --- what the buttons do

async function writeDraft(text) {
  const chat = chats[kind];
  chat.waiting = text;
  const worked = await run(async () => { chats[kind] = await ask(`/api/chats/${kind}/draft`, { text }); });
  chat.waiting = "";
  draw();
  if (!worked) $("message").value = text; // nothing typed is lost
  fitMessage();
  if (worked) document.querySelector(".note")?.focus();
}

async function writeFromNote(text) {
  if (!text.trim()) return;
  // If it fails, the note is still in chat.note.
  await run(async () => { chats[kind] = await ask(`/api/chats/${kind}/note`, { text }); });
}

async function decide(decision, text = "") {
  const { draft } = chats[kind];
  const final = decision === "accept" ? draft.text : text.trim();
  const copying = decision === "reject" ? null : copy(final);
  const worked = await run(async () => {
    chats[kind] = await ask(`/api/chats/${kind}/decision`, { decision, text });
    chats[kind].fresh = decision !== "reject";
  });
  if (!worked) return;
  if (decision === "reject") toast("Rejected. Paste a message to try again.");
  else if (await copying) toast("Saved and copied. Paste it in your chat app.");
  else toast("Saved. Your browser blocked copying, so use the Copy button.");
  $("message").focus();
}

// --- drawing

function draw() {
  $("kind").replaceChildren(...KINDS.map((name) => {
    const element = button(name, () => show(name), name);
    element.setAttribute("aria-pressed", String(name === kind));
    return element;
  }));
  if (chats[kind]) drawChat();
  for (const element of document.querySelectorAll("form button, #restart")) {
    element.disabled = busy || !chats[kind];
  }
}

function drawChat() {
  const { turns, draft, waiting, fresh } = chats[kind];
  const parts = turns.map((turn) => make("div", `bubble ${turn.mine ? "mine" : "them"}`, turn.text));
  if (fresh && parts.length) parts.at(-1).classList.add("solid");
  chats[kind].fresh = false;
  const last = turns.at(-1);
  if (last?.mine) parts.push(button("Copy", () => copyAgain(last.text), "quiet copy"));
  const incoming = waiting || draft?.incoming;
  if (incoming) parts.push(make("div", "bubble them", incoming));
  if (busy && incoming) parts.push(drawThinking());
  else if (draft) parts.push(drawDraft(draft));
  if (!parts.length) {
    parts.push(make("p", "empty", `Paste a message from ${WHO[kind]}, and mini_me drafts your reply.\nIt stays on this machine, and nothing is sent.`));
  }
  $("chat").replaceChildren(...parts);
  $("chat").scrollTop = $("chat").scrollHeight;
}

function mini() {
  const image = make("img");
  Object.assign(image, { src: "/static/mini.svg", alt: "", width: 34, height: 34 });
  return image;
}

function drawThinking() {
  const row = make("div", "draft");
  const dots = make("div", "bubble ghost thinking");
  dots.setAttribute("role", "img");
  dots.setAttribute("aria-label", "Writing a draft");
  dots.append(make("i"), make("i"), make("i"));
  row.append(dots, mini());
  return row;
}

function drawDraft(draft) {
  const row = make("div", "draft");
  const bubble = make("div", "bubble ghost", draft.text);
  const count = draft.examples === 1 ? "1 of your examples" : `${draft.examples} of your examples`;
  const earlier = draft.answered_at && new Date(draft.answered_at).toLocaleDateString(undefined, { dateStyle: "long" });
  const about = make("p", "about", earlier
    ? `You answered this before, on ${earlier}. Is it still true?`
    : `Draft for ${kind}, ${draft.examples ? `using ${count}` : "with no examples yet"}`);
  const actions = make("div", "actions");
  const blank = draft.needs_owner && !earlier; // nothing in it worth editing
  row.append(bubble, mini(), about);
  if (draft.needs_owner) {
    row.append(make("p", "look", earlier
      ? "Personal details were hidden when this was saved. Fill in the [brackets]."
      : "Only you know this part. A few words are enough."));
  } else if (draft.flags.length) {
    row.append(make("p", "look", `Look twice: ${draft.flags.join(", ")}`));
  }

  const edit = () => {
    const box = make("textarea", "ghost");
    box.value = draft.text;
    box.rows = Math.max(2, draft.text.split("\n").length);
    box.setAttribute("aria-label", "Your version");
    bubble.replaceWith(box);
    actions.replaceChildren(
      button("Cancel", draw, "quiet"),
      button("Save and copy", () => box.value.trim() && decide("edit", box.value), "main"),
    );
    box.focus();
  };
  const chat = chats[kind];
  const addNote = () => {
    const box = make("textarea", "note");
    box.value = chat.note || "";
    box.placeholder = "What do you want to say? Like: kal subah";
    box.rows = 1;
    box.setAttribute("aria-label", "What you want to say, in a few words");
    box.oninput = () => { chat.note = box.value; };
    box.onkeydown = (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        writeFromNote(box.value);
      }
    };
    actions.before(box);
    actions.replaceChildren(
      blank ? button("Reject", () => decide("reject"), "quiet")
        : button("Cancel", () => { chat.note = ""; draw(); }, "quiet"),
      button("Use as is", () => box.value.trim() && decide("edit", box.value)),
      button("Write it for me", () => writeFromNote(box.value), "main"),
    );
    return box;
  };
  row.append(actions);
  if (blank || chat.note) {
    addNote();
    return row;
  }
  actions.append(
    button("Reject", () => decide("reject"), "quiet"),
    button("Add a note", () => addNote().focus()),
  );
  if (draft.needs_owner) actions.append(button("Edit", edit, "main"));
  else actions.append(button("Edit", edit), button("Accept and copy", () => decide("accept"), "main"));
  return row;
}

function fitMessage() {
  const box = $("message");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight + 2}px`;
}

// --- start

$("restart").onclick = () => run(async () => { chats[kind] = await ask(`/api/chats/${kind}/restart`, {}); });
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("message").value.trim();
  if (!text || busy || !chats[kind]) return;
  $("message").value = "";
  writeDraft(text);
};
$("message").oninput = fitMessage;
$("message").onkeydown = (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("compose").requestSubmit();
  }
};

run(async () => { chats = await ask("/api/home"); }).then(() => $("message").focus());
