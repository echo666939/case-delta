"use strict";
const get = id => document.getElementById(id);
const assets = JSON.parse(get("assets").textContent);
const files = ["baseline", "candidate"];
const runs = new Map(), problems = new Map();
let output = "", returnFocus;
function message(text, error = false) {
  get("status").textContent = text;
  get("status").classList.toggle("error", error);
}
function setChoices(select, options, hint) {
  const previous = select.value;
  select.replaceChildren(new Option(hint, ""));
  for (const name of options) select.add(new Option(name, name));
  if (options.length === 1) select.value = options[0];
  else if (options.includes(previous)) select.value = previous;
  select.disabled = !options.length;
}
function refresh() {
  get("compare").disabled = true;
  get("choices").hidden = true;
  if (problems.size) return message(problems.values().next().value, true);
  if (files.some(id => get(id).files[0] && !runs.has(id))) return message("Reading local files…");
  if (runs.size < 2) return message("Choose both files to compare them.");
  const a = runs.get("baseline"), b = runs.get("candidate");
  if (a.format !== b.format) return message("Choose two files with the same format.", true);
  if (a.format === "lm") {
    get("choices").hidden = false;
    const common = [...a.groups.keys()].filter(name => b.groups.has(name)).sort();
    const filter = get("filter"), metric = get("metric");
    setChoices(filter, common, "Select a filter");
    const left = a.groups.get(filter.value), right = b.groups.get(filter.value);
    const names = left && right ? [...left.metrics].filter(name => right.metrics.has(name)).sort() : [];
    setChoices(metric, names, "Select a metric");
    if (!common.length) return message("The two logs have no common filter.", true);
    if (!filter.value) return message("Select the filter to compare.");
    if (!names.length) return message("This filter has no shared metric with a binary score on every row.", true);
    if (!metric.value) return message("Select the metric to compare.");
  }
  get("compare").disabled = false;
  message("Ready to compare.");
}
for (const id of files) {
  get(id).addEventListener("change", async () => {
    const file = get(id).files[0];
    runs.delete(id);
    problems.delete(id);
    get("filter").replaceChildren();
    get("metric").replaceChildren();
    refresh();
    if (!file) return;
    try {
      const run = await readRun(file);
      if (get(id).files[0] === file) runs.set(id, run);
    } catch (error) {
      if (get(id).files[0] === file) problems.set(id, file.name + ": " + error.message);
    }
    refresh();
  });
}
get("filter").addEventListener("change", () => { get("metric").replaceChildren(); refresh(); });
get("metric").addEventListener("change", refresh);

const htmlText = s => s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
function renderReport(r, baseline, candidate, note) {
  const count = n => n.toLocaleString("en-US");
  const pct = n => (100 * n / r.cases).toFixed(2);
  const changes = JSON.stringify({regressed: r.regressed, fixed: r.fixed})
    .replaceAll("<", "\\u003c").replaceAll(">", "\\u003e").replaceAll("&", "\\u0026");
  const fields = {total: count(r.cases), before: count(r.baseline_passed), after: count(r.candidate_passed),
    baseline: htmlText(baseline), candidate: htmlText(candidate),
    baseline_rate: pct(r.baseline_passed), candidate_rate: pct(r.candidate_passed),
    delta: (r.delta_pp >= 0 ? "+" : "") + r.delta_pp.toFixed(2),
    fixed: count(r.fixed.length), regressed: count(r.regressed.length),
    changed: count(r.fixed.length + r.regressed.length), both_passed: count(r.both_passed),
    both_failed: count(r.both_failed), changes, note: note ? '<footer class="source">' + htmlText(note) + "</footer>" : ""};
  return assets.template.replace(/\$(\w+)/g, (_, key) => {
    if (!Object.hasOwn(fields, key)) throw Error("Unknown report field: " + key);
    return fields[key];
  });
}
function show(html, trigger) {
  output = html;
  returnFocus = trigger;
  get("report").srcdoc = html;
  get("setup").hidden = true;
  get("review").hidden = false;
  get("back").focus();
}
get("form").addEventListener("submit", event => {
  event.preventDefault();
  if (get("compare").disabled) return;
  const a = runs.get("baseline"), b = runs.get("candidate");
  const isLm = a.format === "lm";
  const filter = isLm ? get("filter").value : "", metric = isLm ? get("metric").value : "passed";
  try {
    const result = compareRuns(a, b, filter, metric);
    const note = isLm ? "lm-eval metric " + metric + " · filter " + filter : "";
    show(renderReport(result, get("baseline").files[0].name, get("candidate").files[0].name, note), get("compare"));
  } catch (error) { message(error.message, true); }
});
get("demo").addEventListener("click", () => show(assets.demo, get("demo")));
get("back").addEventListener("click", () => {
  get("review").hidden = true;
  get("setup").hidden = false;
  get("report").removeAttribute("srcdoc");
  output = "";
  returnFocus.focus();
});
get("download").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([output], {type:"text/html;charset=utf-8"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "case-delta-report.html";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
});
