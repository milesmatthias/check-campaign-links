"use strict";

const lookup = document.querySelector("#lookup");
const channel = document.querySelector("#channel");
const worker = document.querySelector("#worker");
const result = document.querySelector("#result");
const detail = document.querySelector("#detail");
const context = document.querySelector("#context");
const proof = document.querySelector("#proof");

function selected(menu) {
  const raw = menu.selectedOptions[0].dataset.info;
  return raw ? JSON.parse(raw) : null;
}

function link(release, key, index, label) {
  const [path, lines] = release.files[key];
  const [start, end] = lines[index];
  const a = document.createElement("a");
  a.href = `https://github.com/gitroomhq/postiz-app/blob/${release.commit}/${path}#L${start}-L${end}`;
  a.textContent = label;
  proof.append(a);
}

function update() {
  const release = selected(worker);
  const provider = selected(channel);
  const verdict = release && provider.versions[worker.value];
  const message = {
    empty: "Sends an empty field",
    omitted: "Leaves out the description",
    capped: "Keeps the first 500 UTF-16 units",
    mapped: provider.max_utf16_if_mapped
      ? "Includes the description up to 1,000 UTF-16 units"
      : "Includes the description"
  };
  const action = {
    empty: "Hold the post if a description is required.",
    omitted: "Hold the post if a description is required.",
    capped: "If the text is longer, hold for an approved edit.",
    mapped: provider.max_utf16_if_mapped
      ? "Longer text can fail validation. Ask for an approved edit."
      : "Check the published image separately."
  };
  proof.replaceChildren();
  context.textContent = provider.name + " · " + (worker.value ? "Postiz " + worker.value : "Unverified release");
  result.dataset.verdict = verdict || "unknown";
  if (!verdict) {
    result.textContent = "Unknown for this worker";
    detail.textContent = "Confirm the exact build and request before relying on the description. Hold if required.";
    return;
  }
  result.textContent = message[verdict];
  detail.textContent = provider.note + " " + action[verdict];
  const key = provider.shared || channel.value;
  link(release, key, 0, "View request code");
  if (provider.max_utf16_if_mapped && verdict !== "omitted") {
    link(release, key, 1, "Check length limit");
  }
  if (provider.shared) link(release, channel.value, 0, "View channel code");
  if (worker.value === "2.25.2") {
    detail.textContent += " Treat (post:...) in a description as unknown in this release.";
  }
}

channel.addEventListener("change", update);
worker.addEventListener("change", update);
window.addEventListener("pageshow", update);
update();
lookup.hidden = false;
