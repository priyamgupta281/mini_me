"use strict";
// Text always goes in with textContent, never as HTML: messages come from other people.

const $ = (id) => document.getElementById(id);
const KINDS = ["friend", "work"];
const WHO = { friend: "a friend", work: "work" };
const STOPPED = "mini_me has stopped. Start it again in the terminal, then reload this page.";
let chats = {}; // one for each kind, and the assistant's
let kind = "friend"; // the one on screen
let busy = false;
let toastTimer;
let recording = null; // set while the microphone is on
let asking = false; // while the browser asks to use the microphone
const MAX_SECONDS = 30;
const CAN_RECORD = Boolean(navigator.mediaDevices && window.MediaRecorder);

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

async function request(path, body) {
  let response;
  try {
    response = await fetch(path, body && {
      method: "POST",
      headers: { "Content-Type": body instanceof Blob ? body.type : "application/json" },
      body: body instanceof Blob ? body : JSON.stringify(body),
    });
  } catch {
    throw new Error(STOPPED);
  }
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : "That didn't work.");
  }
  return response;
}

const ask = async (path, body) => (await request(path, body)).json();

function showProblem(text) {
  $("problem").textContent = text;
  $("problem").hidden = false;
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
    showProblem(error.message);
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

// --- speaking

// Shows the button as "Speak" or "Stop". The icon comes from app.css, and the word is for tooltips and screen readers.
function setMicrophone(element, name) {
  element.title = name;
  element.setAttribute("aria-label", name);
  element.classList.toggle("live", name === "Stop");
}

// Turns the microphone on, and calls `started`. Resolves once it's off, to a WAV file, or to null if
// it was cancelled.
async function record(started) {
  let microphone;
  try {
    microphone = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (error) {
    throw new Error(error.name === "NotFoundError"
      ? "No microphone was found."
      : "mini_me can't use the microphone. Allow it for this page in your browser, then try again.");
  }
  const parts = [];
  const recorder = new MediaRecorder(microphone);
  recorder.ondataavailable = (event) => parts.push(event.data);
  const stopped = new Promise((resolve) => { recorder.onstop = resolve; });
  let cancelled = false;
  const stop = () => recorder.state !== "inactive" && recorder.stop();
  recording = { stop, cancel: () => { cancelled = true; stop(); } };
  const timer = setTimeout(stop, MAX_SECONDS * 1000);
  recorder.start();
  started();
  await stopped;
  clearTimeout(timer);
  microphone.getTracks().forEach((track) => track.stop());
  recording = null;
  return cancelled ? null : toWav(new Blob(parts, { type: recorder.mimeType }));
}

// What the model takes: one channel, 16-bit, 16,000 samples a second.
async function toWav(blob) {
  const rate = 16000;
  const data = await blob.arrayBuffer();
  const sound = await new OfflineAudioContext(1, 1, rate).decodeAudioData(data).catch(() => {
    throw new Error("Nothing was recorded. Check your microphone and try again.");
  });
  const length = Math.min(sound.length, rate * MAX_SECONDS);
  const view = new DataView(new ArrayBuffer(44 + length * 2));
  const write = (at, text) => [...text].forEach((letter, i) => view.setUint8(at + i, letter.charCodeAt(0)));
  write(0, "RIFF"); view.setUint32(4, 36 + length * 2, true); write(8, "WAVEfmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  write(36, "data"); view.setUint32(40, length * 2, true);
  const samples = sound.getChannelData(0);
  for (let i = 0; i < length; i += 1) {
    view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, samples[i])) * 32767, true);
  }
  return new Blob([view], { type: "audio/wav" });
}

// Starts recording, or stops it. `add` gets the words, to put in `box`.
async function speak(microphone, box, add) {
  if (recording) {
    recording.stop();
    return;
  }
  if (asking) return;
  asking = true;
  microphone.disabled = true;
  const started = () => {
    asking = false;
    if (!box.isConnected) { recording.cancel(); return; } // they moved on while it was asking
    microphone.disabled = false;
    setMicrophone(microphone, "Stop");
    box.placeholder = "Listening…";
  };
  let failure;
  const sound = await record(started).catch((error) => { failure = error; });
  asking = false;
  if (!sound && !failure) return;
  await run(async () => {
    if (failure) throw failure;
    const { text } = await ask("/api/voice", sound);
    add(text);
  });
}

const join = (before, text) => [before?.trim(), text].filter(Boolean).join(" ");

// --- drawing

function draw() {
  recording?.cancel(); // its button is about to go, or its chat isn't on screen
  setMicrophone($("speak"), "Speak");
  const helping = kind === "assistant";
  const writing = Boolean(chats.assistant?.writing); // only while the assistant is on screen
  $("message").placeholder = helping ? "Ask anything" : "Paste their message";
  $("message").setAttribute("aria-label", helping ? "Your message" : "Their message");
  $("send").textContent = helping ? "Send" : "Draft";
  $("send").hidden = writing;
  $("stop").hidden = !writing;
  $("attach").hidden = !helping;
  drawAdded(helping && chats.assistant?.added);
  $("chat").setAttribute("aria-busy", String(writing)); // read it out once it's whole
  $("assistant").setAttribute("aria-pressed", String(helping));
  $("kind").replaceChildren(...KINDS.map((name) => {
    const element = button(name, () => show(name), name);
    element.setAttribute("aria-pressed", String(name === kind));
    return element;
  }));
  if (chats[kind]) (helping ? drawAssistant : drawChat)();
  for (const element of document.querySelectorAll("form button:not(#stop), #restart, #assistant")) {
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
    const microphone = button("", async () => {
      await speak(microphone, box, (text) => { chat.note = join(chat.note, text); });
      document.querySelector(".note")?.focus();
    }, "mic");
    setMicrophone(microphone, "Speak");
    actions.before(box);
    actions.replaceChildren(
      blank ? button("Reject", () => decide("reject"), "quiet")
        : button("Cancel", () => { chat.note = ""; draw(); }, "quiet"),
      ...(CAN_RECORD ? [microphone] : []),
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

$("restart").onclick = () => run(async () => {
  chats[kind] = await ask(kind === "assistant" ? "/api/assistant/restart" : `/api/chats/${kind}/restart`, {});
});
$("assistant").onclick = () => show("assistant");
$("stop").onclick = stopAssistant;
$("attach").onclick = () => $("file").click();
$("file").onchange = () => {
  addFile($("file").files[0]);
  $("file").value = ""; // so the same file can be added again
};
$("message").onpaste = (event) => {
  const file = event.clipboardData.files[0];
  // Text copied from Word or Excel comes with a picture of itself. Keep the text.
  if (!file || kind !== "assistant" || event.clipboardData.getData("text/plain")) return;
  event.preventDefault();
  addFile(file);
};
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("message").value.trim();
  const added = kind === "assistant" && chats.assistant?.added;
  if ((!text && !added) || busy || !chats[kind]) return;
  $("message").value = "";
  fitMessage();
  if (kind === "assistant") askAssistant(text, added || null);
  else writeDraft(text);
};
$("speak").hidden = !CAN_RECORD;
$("speak").onclick = async () => {
  await speak($("speak"), $("message"), (text) => { $("message").value = join($("message").value, text); });
  fitMessage();
  $("message").focus();
};
$("message").oninput = fitMessage;
$("message").onkeydown = (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("compose").requestSubmit();
  }
};

run(async () => { chats = await ask("/api/home"); }).then(() => $("message").focus());
