"use strict";

(() => {
  const byId = id => document.getElementById(id);
  const version = byId("version");
  const event = byId("event");
  const result = byId("outcome");
  const reason = byId("reason");
  const step = byId("step");
  const match = byId("match");

  function explain() {
    const row = version.selectedOptions[0].dataset;
    const sample = event.value === "test";
    const unknown = version.value === "other";
    byId("evidence").hidden = unknown;
    step.removeAttribute("href");
    match.removeAttribute("href");
    if (unknown) {
      result.textContent = "This release needs its own check";
      reason.textContent = "Identify the workflow that actually ran and the matching worker version. Leave the retry on hold while you verify the post separately.";
      return;
    }
    step.textContent = sample ? "Test button" : "Workflow";
    match.textContent = sample ? "Test endpoint" : "Database lookup";
    step.href = sample ? row.ui : row.flow;
    match.href = sample ? row.test : row.lookup;
    if (sample) {
      result.textContent = "The test skips your post";
      reason.textContent = "Postiz shows green before sending two fixed sample rows. Check the receiver’s status and error body for that request.";
    } else if (event.value === "missing") {
      if (row.group === "internal_if_missing") {
        result.textContent = "The lookup can still find A";
        reason.textContent = "If the workflow reaches notification without a platform ID, it passes internal ID A. Confirm the post separately on the platform.";
      } else {
        result.textContent = "No automatic switch to A";
        reason.textContent = "This workflow passes the platform ID as supplied. A missing ID leaves the result uncertain. Check the saved row and the platform before any retry.";
      }
    } else if (row.group === "internal_only") {
      result.textContent = "An empty array fits this example";
      reason.textContent = "The webhook looks for a Postiz post with internal ID C. The saved post has ID A, so the lookup finds nothing and can send [].";
    } else {
      result.textContent = "The second lookup should find A";
      reason.textContent = "When internal ID C misses, Postiz tries releaseId C on channel B. If that row existed then, different IDs alone cannot explain []. Check the timing and received body.";
    }
  }

  version.addEventListener("change", explain);
  event.addEventListener("change", explain);
  window.addEventListener("pageshow", explain);
  explain();
  byId("example").hidden = false;
})();
