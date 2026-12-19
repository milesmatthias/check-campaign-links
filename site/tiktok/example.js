"use strict";

const controls = document.getElementById("choices");
const rows = [...document.querySelectorAll(".demo tbody tr")];
const original = rows.map(row => row.cells[0].textContent);
const summaries = {
  rounded: "0 of 3 IDs match. Every row rounded to the same number. The original digits are missing from this report.",
  first: "1 of 3 IDs matches. A correct first link can hide two other posts from the same upload.",
  exact: "3 of 3 IDs match. The report preserves the full list. Check current visibility separately."
};

function select(view) {
  for (const button of controls.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.view === view));
  }
  rows.forEach((row, i) => {
    const cell = row.cells[1];
    if (view === "first" && i > 0) {
      cell.textContent = "Omitted";
      return;
    }
    const source = original[i];
    const value = view === "rounded" ? String(Number(source)) : source;
    const mark = document.createElement("mark");
    mark.textContent = value.slice(-3);
    mark.classList.toggle("same", value === source);
    cell.replaceChildren(value.slice(0, -3), mark);
  });
  document.getElementById("outcome").textContent = summaries[view];
}

for (const button of controls.querySelectorAll("button")) {
  button.addEventListener("click", () => select(button.dataset.view));
}
controls.hidden = false;
