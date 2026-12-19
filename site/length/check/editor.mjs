import {measure, lengthTool} from "./count.mjs";

const example = "We're opening the print studio this Saturday. Bring a sketch or a photograph and try making a two-color poster with our team. We'll have ink, paper and spare aprons ready. Reserve a free place in the morning or afternoon session. https://example.org/spring?utm_source=bluesky&utm_campaign=workshop";
const notes = {
  empty_text: "Enter one draft or reply with visible text.",
  input_too_large: "Use the offline checker for content over 65,536 UTF-16 units.",
  control_or_encoding: "Check the original content for control characters or invalid Unicode.",
  formatted_text: "Formatting can change the count. Check the original with Postiz.",
  html_reference: "An HTML reference could change the count. Review the original with Postiz."
};
const el = id => document.getElementById(id);
const draft = el("draft");
const quantity = n => n === 1 ? "1 unit" : n + " units";

function update() {
  const content = draft.value;
  const empty = content === "";
  const report = measure(content);
  el("sample").hidden = !empty;
  el("shorten").hidden = content !== example;
  el("clear").hidden = empty;
  el("result").dataset.state = empty ? "empty" : report.status;
  el("total").textContent = String(report.postiz_units ?? "—");
  let verdict, detail;
  if (empty) {
    verdict = "Waiting for text";
    detail = "The count updates as you type.";
  } else if (report.status === "review") {
    verdict = "Review needed";
    detail = notes[report.reason];
  } else {
    const {remaining, text_units, escape_extra, format} = report;
    verdict = remaining < 0 ? quantity(-remaining) + " over" :
      remaining === 0 ? "At the limit" : quantity(remaining) + " left";
    detail = quantity(text_units) + " of text";
    if (escape_extra) detail += " + " + escape_extra + " for HTML escaping";
    if (format === "paragraphs") detail += " after removing paragraph tags";
    detail += ".";
    if (remaining < 0) detail += " Shorten the copy and keep the link intact.";
  }
  el("verdict").textContent = verdict;
  el("detail").textContent = detail;
}

function setDraft(text) {
  draft.value = text;
  update();
  if (text) {
    el("result").focus({preventScroll: true});
    draft.scrollTop = draft.scrollHeight;
  } else {
    draft.focus();
  }
}
draft.addEventListener("input", update);
el("sample").addEventListener("click", () => setDraft(example));
el("shorten").addEventListener("click", () => setDraft(example.replace("free place", "free spot")));
el("clear").addEventListener("click", () => setDraft(""));
draft.value = "";
update();
el("fallback").hidden = true;
document.querySelector(".editor").hidden = false;

// Optional browser API. Registration failure must leave the editor usable.
let controller;
async function offerTool() {
  try {
    if (typeof document.modelContext?.registerTool !== "function") return;
    controller = new AbortController();
    const {signal} = controller;
    await document.modelContext.registerTool(lengthTool, {signal});
    if (!signal.aborted) el("agent").hidden = false;
  } catch {
    // No extra permissions, origin trial or polyfill required for manual use.
  }
}
window.addEventListener("pagehide", () => {
  draft.value = "";
  update();
  controller?.abort();
  el("agent").hidden = true;
});
window.addEventListener("pageshow", event => {
  if (event.persisted) offerTool();
});
offerTool();
