import {planPostizDay, zoneNames} from "./postiz-day.mjs";

const element = id => document.getElementById(id);
const fields = ["day","zone","from","until"].map(element);
const buttons = [...document.querySelectorAll("[data-example]")];
const examples = [
  ["São Paulo", "2027-01-01","America/Sao_Paulo","2027-01-01T00:00:00Z","2027-01-01T23:59:59Z"],
  ["São Paulo", "2027-01-01","America/Sao_Paulo","2026-12-01T03:00:00Z","2027-01-01T02:59:59Z"],
  ["New York", "2026-11-01","America/New_York","2026-11-01T04:00:00Z","2026-11-02T03:59:59.999Z"],
  ["Vancouver", "2026-12-31","America/Vancouver","2026-12-31T08:00:00Z","2027-01-01T07:59:59.999Z"]
];
const signs = {
  invalid_day: "Enter a real date between 2010 and 2028.",
  unknown_zone: "Choose an IANA zone such as Europe/Paris or UTC. Abbreviations like EST are ambiguous.",
  skipped_day: "This date did not occur in that zone. Verify the intended local date.",
  split_day: "This date occurred in separate intervals. Check the individual timestamps before requesting a range."
};
const set = (id, value) => { element(id).textContent = value; };
const zones = zoneNames();
const zoneMap = new Map(zones.map(name => [name.toLowerCase(),name]));
for (const name of zones) {
  const o = document.createElement("option");
  o.value = name;
  element("zones").append(o);
}
let query = null;

function duration(ms) {
  // Keep the strip easy to read. Expanded intervals retain every millisecond.
  const nearest = Math.round(ms / 60000) * 60000;
  if (nearest >= 60000 && nearest !== ms && Math.abs(ms - nearest) < 1000)
    return "≈" + duration(nearest);
  const values = [];
  for (const [span, unit] of [[3600000,"h"],[60000,"m"],[1000,"s"],[1,"ms"]]) {
    if (ms >= span) values.push(Math.floor(ms/span) + unit);
    ms %= span;
  }
  return values.join(" ") || "0s";
}
function selection(which) {
  buttons.forEach((b,i) => b.setAttribute("aria-pressed",String(which === i)));
  const row = examples[which];
  set("input-title",row ? "Example in " + row[0] : "Your dates");
  if (row) fields.forEach((f,i) => {f.value = row[i+1];});
  render();
}
function render() {
  const [day,name,from,until] = fields.map(f => f.value.trim());
  const zone = zoneMap.get(name.toLowerCase()) || name;
  const input = {day,zone};
  if (from || until) Object.assign(input, {startDate:from,endDate:until});
  const data = planPostizDay(input);
  const prior = data.previous;
  query = data.query;
  element("omit").disabled = !from && !until;
  element("plot").hidden = true;
  element("bounds").hidden = !query;
  element("clock").hidden = true;
  element("gaps").replaceChildren();
  set("copied","");
  for (const id of ["command","start","end","clock","inside","outside"]) set(id,"");
  fields.forEach(f => f.removeAttribute("aria-invalid"));
  if (!query) {
    set("verdict","Check the date and zone");
    set("detail",(!day || !name) ? "Enter the day you scheduled and the time zone set in Postiz." : signs[data.status]);
    if (day && name) fields[data.status === "unknown_zone" ? 1 : 0].setAttribute("aria-invalid","true");
    return;
  }
  const {startDate,endDate} = query;
  set("start",startDate);
  set("end",endDate);
  set("command",'postiz posts:list --startDate "' + startDate + '" --endDate "' + endDate + '"');
  const length = data.duration_minutes * 60000;
  const status = prior.coverage;
  const label = {
    full: "The dates covered the whole day",
    none: "The request missed the entire day",
    partial: "The request missed part of the day",
    unchecked: "The full day spans " + duration(length),
    unknown: "Check both earlier timestamps"
  };
  const detail = {
    full: "A post may still be missing from the response. Check the original ID, workspace and filters.",
    none: "Search the scheduled month with the full UTC range below. Keep the retry on hold.",
    partial: "Use the full UTC range below before deciding whether the post is missing.",
    unchecked: "Use both limits below for List Posts. A date range alone cannot verify delivery.",
    unknown: "Enter both limits in order, including seconds and Z or a UTC offset. Or clear the range."
  };
  set("verdict",label[status]);
  set("detail",detail[status]);
  if (status === "unknown") fields.slice(2).forEach(f => f.setAttribute("aria-invalid","true"));
  if (prior.missing) {
    const included = length - prior.missing_ms;
    const x = included ? Math.max(0,Date.parse(from)-Date.parse(startDate)) : 0;
    element("covered").setAttribute("x",String(560*x/length));
    element("covered").setAttribute("width",String(560*included/length));
    set("inside", duration(included) + " included");
    set("outside", duration(prior.missing_ms) + " missed");
    element("plot").hidden = false;
    for (const gap of prior.missing) {
      const item = document.createElement("li");
      item.textContent = "Missed " + gap.startDate + " through " + gap.endDate;
      element("gaps").append(item);
    }
    if (!prior.missing.length) {
      const item = document.createElement("li");
      item.textContent = "No date gaps in this request.";
      element("gaps").append(item);
    }
  }
  if (data.runtime_clock !== "agrees_at_boundaries") {
    const text = data.runtime_clock === "unknown" ? "This browser could not check the zone." :
      "Your browser and the 2026f rules disagree about this day.";
    set("clock", text + " The dates below use IANA 2026f. Verify the current rules and the clock used by Postiz.");
    element("clock").hidden = false;
  }
}
buttons.forEach((b,i) => b.addEventListener("click",() => selection(i)));
fields.forEach(f => f.addEventListener("input",() => selection(-1)));
function clear() {
  fields.forEach(f => {f.value="";});
  selection(-1);
}
element("clear").addEventListener("click",() => {clear();fields[0].focus();});
element("omit").addEventListener("click",() => {
  fields.slice(2).forEach(f => {f.value="";});
  selection(-1);
  fields[2].focus();
});
element("copy").addEventListener("click",async () => {
  const source = query;
  if (!source) return;
  try {
    await navigator.clipboard.writeText(JSON.stringify(source));
    if (source === query) set("copied","Copied both UTC dates.");
  } catch {
    if (source === query) set("copied","Select the two dates above to copy them manually.");
  }
});

const tool = {
  name:"plan_postiz_day",
  description:"Check why a scheduled Postiz post is missing from a calendar day. " +
    "Calculate inclusive UTC List Posts bounds and compare an optional prior query. " +
    "Uses IANA 2026f for 2010–2028. Does not read posts or authorize retries. " +
    "Use only approved dates and zone names. Never pass credentials or post content.",
  inputSchema:{
    type:"object",
    properties:{
      day:{type:"string",description:"Local date in YYYY-MM-DD form, 2010–2028."},
      zone:{type:"string",description:"Exact IANA zone configured in Postiz, such as America/Sao_Paulo, or UTC."},
      startDate:{type:"string",description:"Earlier List Posts start timestamp. Include seconds and Z or an offset. Supply both limits or neither."},
      endDate:{type:"string",description:"Inclusive earlier end timestamp with seconds and Z or an offset."}
    },
    required:["day","zone"],additionalProperties:false
  },
  annotations:{readOnlyHint:true},
  async execute(input) { return planPostizDay(input); }
};
let active;
async function offer() {
  try {
    if (typeof document.modelContext?.registerTool !== "function") return;
    active = new AbortController();
    const {signal} = active;
    await document.modelContext.registerTool(tool,{signal});
    if (!signal.aborted) element("agent").hidden = false;
  } catch { /* The inputs work without browser agent support. */ }
}
window.addEventListener("pagehide",() => {
  clear();
  active?.abort();
  element("agent").hidden = true;
});
window.addEventListener("pageshow",event => { if (event.persisted) {clear();offer();} });
selection(0);
element("planner").hidden = false;
offer();
