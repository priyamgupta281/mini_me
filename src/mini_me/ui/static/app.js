"use strict";
// Text always goes in with textContent, never as HTML: messages come from other people.

const $ = (id) => document.getElementById(id);
const KINDS = ["friend", "family", "work"];
let contacts = [];
let chats = [];
let current = null; // the open chat, or null on the first screen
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

function keep(chat) {
  chats[chat.id] = chat;
  current = chat;
}

async function loadHome() {
  const home = await ask("/api/home");
  contacts = home.contacts;
  chats = home.chats;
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

function goHome() {
  current = null;
  closeMenu();
  draw();
  $("name").value = "";
  $("similar").hidden = true;
  $("name").focus();
}

async function openChat(name, sure = false) {
  let similar;
  const worked = await run(async () => {
    const answer = await ask("/api/chats", { name, sure });
    similar = answer.similar;
    if (!similar) keep(answer);
  });
  closeMenu();
  if (!worked) return;
  if (similar) askSimilar(name, similar);
  else {
    $("similar").hidden = true;
    $("message").focus();
  }
}

// Two spellings of one person would keep separate answers, but only the owner knows if they are one.
function askSimilar(name, similar) {
  const choices = make("div");
  choices.append(
    button(`Yes, ${similar}`, () => openChat(similar), "main"),
    button(`No, ${name} is someone else`, () => openChat(name, true)),
  );
  $("similar").replaceChildren(make("span", "", `Did you mean ${similar}?`), choices);
  $("similar").hidden = false;
  choices.firstChild.focus();
}

async function writeDraft(text) {
  const chat = current;
  chat.waiting = text;
  const worked = await run(async () => keep(await ask(`/api/chats/${chat.id}/draft`, { text })));
  chat.waiting = "";
  draw();
  if (!worked) $("message").value = text; // nothing typed is lost
  fitMessage();
}

function setKind(audience) {
  const { id, name } = current;
  run(async () => {
    keep(await ask(`/api/chats/${id}/audience`, { audience }));
    if (name) {
      await loadHome();
      toast(`Saved ${name} in your contacts as ${audience}.`);
    }
  });
}

async function decide(decision, text = "") {
  const { id, draft } = current;
  const final = decision === "accept" ? draft.text : text.trim();
  const copying = decision === "reject" ? null : copy(final);
  const worked = await run(async () => {
    keep(await ask(`/api/chats/${id}/decision`, { decision, text }));
    current.fresh = decision !== "reject";
  });
  if (!worked) return;
  if (decision === "reject") toast("Rejected. Paste a message to try again.");
  else if (await copying) toast("Saved and copied. Paste it in your chat app.");
  else toast("Saved. Your browser blocked copying, so use the Copy button.");
  $("message").focus();
}

function closeMenu() {
  $("side").classList.remove("open");
  $("menu").setAttribute("aria-expanded", "false");
}

// --- drawing

function draw() {
  drawPeople();
  $("welcome").hidden = Boolean(current);
  $("chat").hidden = $("compose").hidden = $("restart").hidden = !current;
  $("title").textContent = current ? current.name || "Someone new" : "New chat";
  drawKind();
  if (current) drawChat();
  for (const element of document.querySelectorAll("form button, #new, #restart")) {
    element.disabled = busy;
  }
}

function drawPeople() {
  const rows = contacts.map((contact) => ({ ...contact }));
  for (const chat of chats) {
    const same = (row) => chat.name && row.name.toLowerCase() === chat.name.toLowerCase();
    const row = rows.find(same);
    if (row) row.chat = chat;
    else rows.unshift({ name: chat.name || "Someone new", audience: chat.audience, chat });
  }
  $("people").replaceChildren(...rows.map((row) => {
    const open = () => {
      if (!row.chat) return openChat(row.name);
      current = row.chat;
      closeMenu();
      draw();
    };
    const element = button("", open, row.audience || "");
    element.append(make("span", "", row.name), make("small", "", row.audience || ""));
    if (current && row.chat === current) element.setAttribute("aria-current", "true");
    return element;
  }));
}

function drawKind() {
  const box = $("kind");
  const chosen = current && (current.draft?.audience || current.audience);
  box.hidden = !current;
  if (!current) return;
  box.className = current.certain ? "" : "guess";
  const label = current.certain ? "" : chosen ? "Best guess:" : "Going by tone, or choose:";
  box.replaceChildren(make("small", "", label), ...KINDS.map((kind) => {
    const element = button(kind, () => setKind(kind), kind);
    element.setAttribute("aria-pressed", String(kind === chosen));
    return element;
  }));
}

function drawChat() {
  const { turns, draft, waiting, fresh } = current;
  const parts = turns.map((turn) => make("div", `bubble ${turn.mine ? "mine" : "them"}`, turn.text));
  if (fresh && parts.length) parts.at(-1).classList.add("solid");
  current.fresh = false;
  const last = turns.at(-1);
  if (last?.mine) parts.push(button("Copy", () => copyAgain(last.text), "quiet copy"));
  const incoming = waiting || draft?.incoming;
  if (incoming) parts.push(make("div", "bubble them", incoming));
  if (busy && incoming) parts.push(drawThinking());
  else if (draft) parts.push(drawDraft(draft));
  if (!parts.length) parts.push(make("p", "empty", "Paste what they wrote, and mini_me drafts your reply."));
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
    : `Draft for ${draft.audience}, ${draft.examples ? `using ${count}` : "with no examples yet"}`);
  const actions = make("div", "actions");
  row.append(bubble, mini(), about);
  if (draft.needs_owner) {
    row.append(make("p", "look", earlier
      ? "Personal details were hidden when this was saved. Fill in the [brackets]."
      : "Only you know this part. Write the reply yourself."));
  } else if (draft.flags.length) {
    row.append(make("p", "look", `Look twice: ${draft.flags.join(", ")}`));
  }

  const edit = () => {
    const box = make("textarea", "ghost");
    const blank = draft.needs_owner && !earlier;
    box.value = blank ? "" : draft.text;
    box.placeholder = blank ? draft.text : "";
    box.rows = Math.max(2, draft.text.split("\n").length);
    box.setAttribute("aria-label", "Your version");
    bubble.replaceWith(box);
    actions.replaceChildren(
      button("Cancel", draw, "quiet"),
      button("Save and copy", () => box.value.trim() && decide("edit", box.value), "main"),
    );
    box.focus();
  };
  actions.append(button("Reject", () => decide("reject"), "quiet"));
  if (draft.needs_owner) actions.append(button("Write it", edit, "main"));
  else actions.append(button("Edit", edit), button("Accept and copy", () => decide("accept"), "main"));
  row.append(actions);
  return row;
}

function fitMessage() {
  const box = $("message");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight + 2}px`;
}

// --- start

$("new").onclick = goHome;
$("restart").onclick = () => run(async () => keep(await ask(`/api/chats/${current.id}/restart`, {})));
$("menu").onclick = () => {
  const open = $("side").classList.toggle("open");
  $("menu").setAttribute("aria-expanded", String(open));
};
$("who").onsubmit = (event) => {
  event.preventDefault();
  openChat($("name").value);
};
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("message").value.trim();
  if (!text || busy) return;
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
document.onkeydown = (event) => { if (event.key === "Escape") closeMenu(); };
document.querySelector("main").onclick = (event) => { if (event.target !== $("menu")) closeMenu(); };

run(loadHome).then(() => $("name").focus());
