"use strict";
// The Assistant tab. It shares the helpers and the box to type in with app.js.
// Answers go in with textContent too, never as HTML.

// The rest of the page waits, because Ollama answers one thing at a time. Stop always works.
// `added` is what addFile() made, or null.
async function askAssistant(question, added) {
  const writing = { question, answer: "", added };
  const before = chats.assistant.exchanges.length;
  Object.assign(chats.assistant, { writing, unanswered: null, added: null });
  await run(async () => {
    let problem = STOPPED; // unless the chat comes back at the end
    try {
      const file = added && { name: added.name, kind: added.kind, data: added.data };
      for await (const line of readLines(await request("/api/assistant", { text: question, file }))) {
        if (line.text) {
          writing.answer += line.text;
          drawProgress();
        } else {
          problem = line.problem;
          chats.assistant = line.chat;
        }
      }
    } catch (error) {
      problem = error instanceof TypeError ? STOPPED : error.message; // it breaks off with a TypeError
    }
    const chat = chats.assistant;
    chat.writing = null;
    if (chat.exchanges.length === before) chat.unanswered = { question, added };
    if (problem) throw new Error(problem);
  });
}

async function stopAssistant() {
  await request("/api/assistant/stop", {}).catch((error) => showProblem(error.message));
  $("message").focus();
}

const MAX_SIDE = 1536; // enough to read small print, for about 1,100 tokens
const MAX_TEXT = 50000; // characters

async function addFile(file) {
  await run(async () => {
    const photo = file.type.startsWith("image/") && !file.type.includes("svg");
    chats.assistant.added = photo ? await readPhoto(file) : await readText(file);
  });
  $("message").focus();
}

// Drawn again as a smaller JPEG. That also drops hidden details, such as where it was taken.
async function readPhoto(file) {
  const photo = await createImageBitmap(file).catch(() => {
    throw new Error("Your browser can't open that photo. Save it as a JPEG or PNG first.");
  });
  const scale = Math.min(1, MAX_SIDE / Math.max(photo.width, photo.height));
  const canvas = make("canvas");
  canvas.width = Math.max(1, Math.round(photo.width * scale));
  canvas.height = Math.max(1, Math.round(photo.height * scale));
  const context = canvas.getContext("2d");
  context.fillStyle = "#fff"; // behind anything see-through
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(photo, 0, 0, canvas.width, canvas.height);
  const small = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
  const bytes = new Uint8Array(await small.arrayBuffer());
  let letters = "";
  for (const byte of bytes) letters += String.fromCharCode(byte);
  return { name: file.name.slice(-200), kind: "photo", data: btoa(letters), url: URL.createObjectURL(small) };
}

async function readText(file) {
  let text = "";
  try {
    if (file.size <= MAX_TEXT * 4) text = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
    if (text.includes("\0")) throw new Error();
  } catch {
    throw new Error("It can read photos and text files, but not this one. You can copy its text and paste it instead.");
  }
  if (file.size > MAX_TEXT * 4 || text.length > MAX_TEXT) throw new Error("That file is too long. Paste the part you need.");
  if (!text.trim()) throw new Error("That file is empty.");
  return { name: file.name.slice(-200), kind: "text", data: text };
}

async function openSaved(id) {
  await run(async () => { chats.assistant = await ask(`/api/assistant/chats/${id}/open`, {}); });
  $("message").focus();
}

const deleteSaved = (id) => run(async () => { chats.assistant = await ask(`/api/assistant/chats/${id}/delete`, {}); });

const removeNote = (text) => run(async () => { chats.assistant = await ask("/api/assistant/notes/remove", { text }); });

async function* readLines(response) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (rest + value).split("\n");
    rest = lines.pop();
    for (const line of lines) yield JSON.parse(line);
  }
}

// --- drawing

function drawAssistant() {
  const { exchanges, start, writing, unanswered, saved } = chats.assistant;
  const parts = [];
  exchanges.forEach((exchange, i) => {
    const { answer, cut, notes } = exchange;
    if (i && i === start) parts.push(make("p", "divider", "This chat is long, so the assistant no longer sees anything above."));
    parts.push(...drawQuestion(exchange), drawAnswer(answer));
    parts.push(...notes.map(drawNote));
    if (cut) parts.push(make("p", "divider", "It stopped at its length limit. Type “go on” for more."));
    parts.push(button("Copy", () => copyAgain(answer), "quiet copy left"));
  });
  if (writing) {
    parts.push(...drawQuestion(writing), drawAnswer(writing.answer));
    parts.at(-1).id = "writing";
  } else if (unanswered) {
    const { question, added } = unanswered;
    parts.push(...drawQuestion(unanswered), button("Try again", () => askAssistant(question, added), "again"));
  }
  if (!parts.length) {
    parts.push(make("p", "empty", "Ask for anything: writing, translating, summarising, ideas or code.\nAdd a photo or a text file, or ask it to save a note.\nIt all stays on this machine. It can be wrong, so check what matters."));
    if (saved.length) parts.push(drawSaved(saved));
  }
  const change = () => $("chat").replaceChildren(...parts);
  if ($("writing")) keepPlace(change);
  else {
    change();
    $("chat").scrollTop = $("chat").scrollHeight;
  }
}

// `added` hasn't been sent yet, and `file` is a saved one.
function drawQuestion({ id, question, added, file }) {
  const parts = [];
  const { name, photo } = file || { name: added?.name, photo: added?.kind === "photo" };
  if (photo && (added || id)) {
    const image = make("img", "photo");
    image.alt = name;
    image.src = added ? added.url : `/api/assistant/photos/${id}`;
    parts.push(image);
  } else if (name) {
    parts.push(make("div", "file", name));
  }
  if (question) parts.push(make("div", "bubble mine", question));
  return parts;
}

function drawNote({ text, kept }) {
  if (!kept) return make("p", "kept", `No longer in your notes: ${text}`);
  const row = make("p", "kept", `Saved to your notes: ${text}`);
  const remove = button("Remove", () => removeNote(text), "quiet");
  remove.setAttribute("aria-label", `Remove from your notes: ${text}`);
  row.append(" ", remove);
  return row;
}

// The file waiting to be sent, above the box.
function drawAdded(added) {
  $("added").hidden = !added;
  if (!added) return;
  const shown = make(added.url ? "img" : "span", "", added.url ? "" : added.name);
  if (added.url) Object.assign(shown, { src: added.url, alt: added.name });
  $("added").replaceChildren(shown, button("Remove", () => {
    chats.assistant.added = null;
    draw();
    $("message").focus();
  }, "quiet"));
}

function drawSaved(saved) {
  const box = make("section", "saved");
  const list = make("ul");
  box.append(make("h2", "", "Earlier chats"), list);
  for (const { id, title, at } of saved) {
    const row = make("li");
    const name = button("", () => openSaved(id), "title");
    const day = new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    name.append(make("span", "", title), make("span", "", day));
    const remove = button("Delete", () => {
      const sure = button("Delete for good", () => deleteSaved(id), "quiet sure");
      remove.replaceWith(sure);
      sure.focus();
    }, "quiet");
    remove.setAttribute("aria-label", `Delete ${title}`);
    row.append(name, remove);
    list.append(row);
  }
  return box;
}

// Changes only the answer being written.
function drawProgress() {
  const answer = drawAnswer(chats.assistant.writing.answer);
  answer.id = "writing";
  keepPlace(() => $("writing").replaceWith(answer));
}

// Follows the answer as it grows, unless they've scrolled up to read.
function keepPlace(change) {
  const chat = $("chat");
  const place = chat.scrollTop;
  const following = chat.scrollHeight - place - chat.clientHeight < 60;
  change();
  chat.scrollTop = following ? chat.scrollHeight : place;
}

function drawAnswer(text) {
  if (!text) {
    const dots = make("div", "bubble them thinking");
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", "Writing an answer");
    dots.append(make("i"), make("i"), make("i"));
    return dots;
  }
  const answer = make("div", "bubble them answer");
  answer.append(...format(text));
  return answer;
}

// The little Markdown it's told to use: paragraphs, lists, headings, bold,
// italics, `code` and code blocks.
function format(text) {
  const parts = [];
  let list = null; // the list being filled
  let paragraph = null;
  let code = null;
  for (const line of text.split("\n")) {
    if (/^\s*```/.test(line)) {
      if (code) code = null;
      else {
        code = make("code");
        const block = make("div", "code");
        const source = code;
        block.append(make("pre"), button("Copy", () => copyAgain(source.textContent), "quiet"));
        block.firstChild.append(code);
        parts.push(block);
      }
      list = paragraph = null;
      continue;
    }
    if (code) {
      code.textContent += (code.textContent && "\n") + line;
      continue;
    }
    const item = line.match(/^(\s*)(?:[-*•]|(\d+)[.)])\s+(.*)$/);
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    if (item) {
      const [, indent, number, words] = item;
      const tag = number ? "OL" : "UL";
      const inner = indent.length > 1 && list; // under the item above
      if (!inner && list?.tagName !== tag) {
        list = make(tag);
        if (number) list.start = Number(number);
        parts.push(list);
      }
      let target = list;
      if (inner) {
        const above = list.lastElementChild;
        if (above.lastElementChild?.tagName !== tag) above.append(make(tag));
        target = above.lastElementChild;
      }
      const row = make("li");
      row.append(...inline(words));
      target.append(row);
      paragraph = null;
    } else if (heading) {
      parts.push(make("p", "heading"));
      parts.at(-1).append(...inline(heading[1].replaceAll("**", "")));
      list = paragraph = null;
    } else if (!line.trim()) {
      paragraph = null; // a list can go on after a gap
    } else {
      if (paragraph) paragraph.append(make("br"));
      else parts.push(paragraph = make("p"));
      paragraph.append(...inline(line));
      list = null;
    }
  }
  return parts;
}

function inline(text) {
  const marked = /(`[^`]+`|\*\*[^*]+\*\*|(?<![\w*])\*[^\s*](?:[^*]*[^\s*])?\*(?![\w*]))/;
  return text.split(marked).filter(Boolean).map((part) => {
    if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) return make("code", "", part.slice(1, -1));
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) return make("strong", "", part.slice(2, -2));
    if (part.length > 2 && part.startsWith("*") && part.endsWith("*")) return make("em", "", part.slice(1, -1));
    return document.createTextNode(part);
  });
}
