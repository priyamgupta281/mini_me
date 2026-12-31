"use strict";
// The Assistant tab. It shares the helpers and the box to type in with app.js.
// Answers go in with textContent too, never as HTML.

// The rest of the page waits, because Ollama answers one thing at a time. Stop always works.
async function askAssistant(question) {
  const writing = { question, answer: "" };
  const before = chats.assistant.exchanges.length;
  Object.assign(chats.assistant, { writing, unanswered: "" });
  await run(async () => {
    let problem = STOPPED; // unless the chat comes back at the end
    try {
      for await (const line of readLines(await request("/api/assistant", { text: question }))) {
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
    if (chat.exchanges.length === before) chat.unanswered = question;
    if (problem) throw new Error(problem);
  });
}

async function stopAssistant() {
  await request("/api/assistant/stop", {}).catch((error) => showProblem(error.message));
  $("message").focus();
}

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
  const { exchanges, start, writing, unanswered } = chats.assistant;
  const parts = [];
  exchanges.forEach(({ question, answer, cut }, i) => {
    if (i && i === start) parts.push(make("p", "divider", "This chat is long, so the assistant no longer sees anything above."));
    parts.push(make("div", "bubble mine", question), drawAnswer(answer));
    if (cut) parts.push(make("p", "divider", "It stopped at its length limit. Type “go on” for more."));
    parts.push(button("Copy", () => copyAgain(answer), "quiet copy left"));
  });
  if (writing) {
    parts.push(make("div", "bubble mine", writing.question), drawAnswer(writing.answer));
    parts.at(-1).id = "writing";
  } else if (unanswered) {
    parts.push(make("div", "bubble mine", unanswered), button("Try again", () => askAssistant(unanswered), "again"));
  }
  if (!parts.length) {
    parts.push(make("p", "empty", "Ask for anything: writing, translating, summarising, ideas or code.\nIt stays on this machine and isn't saved. It can be wrong, so check what matters."));
  }
  const change = () => $("chat").replaceChildren(...parts);
  if ($("writing")) keepPlace(change);
  else {
    change();
    $("chat").scrollTop = $("chat").scrollHeight;
  }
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
