"use strict";

// All cases are fictional. The page makes no requests to run or measure a check.
const group = document.getElementById("choices");
const choices = Array.from(group.querySelectorAll("button"));

function choose(active) {
  for (const button of choices) {
    const selected = button === active;
    button.setAttribute("aria-pressed", String(selected));
    document.getElementById(button.getAttribute("aria-controls")).hidden = !selected;
  }
}

for (const button of choices) {
  button.addEventListener("click", () => choose(button));
}
choose(choices[0]);
group.hidden = false;

const copy = document.getElementById("copy");
const result = document.getElementById("result");
if (navigator.clipboard && window.isSecureContext) {
  copy.hidden = false;
  let reset;
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(document.getElementById("demo").textContent);
      result.className = "sr-only";
      result.textContent = "Demo command copied.";
      copy.textContent = "Copied";
    } catch {
      result.className = "note";
      result.textContent = "Select the command and copy it manually.";
    }
    clearTimeout(reset);
    reset = setTimeout(() => { copy.textContent = "Copy"; }, 2500);
  });
}
