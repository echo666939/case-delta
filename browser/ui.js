"use strict";
const get = id => document.getElementById(id);
const assets = JSON.parse(get("assets").textContent);
const files = ["baseline", "candidate"];
const runs = new Map(), problems = new Map();
let output = "", returnFocus, protectionSource;
const selected = new Set();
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
    both_failed: count(r.both_failed), changes, protection: "", note: note ? '<footer class="source">' + htmlText(note) + "</footer>" : ""};
  return assets.template.replace(/\$(\w+)/g, (_, key) => {
    if (!Object.hasOwn(fields, key)) throw Error("Unknown report field: " + key);
    return fields[key];
  });
}
function show(html, trigger, source) {
  output = html;
  protectionSource = source;
  selected.clear();
  get("protect").disabled = !source.cases.size;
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
    const cases = new Map();
    for (const [id, row] of b.groups.get(filter).cases) {
      if (row.scores.get(metric)) cases.set(id, isLm ? row.hash : null);
    }
    const scope = isLm ? {format: "lm-eval", metric, filter} : {format: "native"};
    show(renderReport(result, get("baseline").files[0].name, get("candidate").files[0].name, note),
      get("compare"), {scope, cases});
  } catch (error) { message(error.message, true); }
});
get("demo").addEventListener("click", () => show(assets.demo, get("demo"),
  {scope: {format: "aya-demo"}, cases: new Map(assets.demoPassed.map(id => [id, null]))}));
get("back").addEventListener("click", () => {
  get("review").hidden = true;
  get("setup").hidden = false;
  get("report").removeAttribute("srcdoc");
  output = "";
  protectionSource = undefined;
  selected.clear();
  returnFocus.focus();
});
function download(contents, type, filename) {
  const url = URL.createObjectURL(new Blob([contents], {type}));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
get("download").addEventListener("click", () => download(output, "text/html;charset=utf-8", "case-delta-report.html"));

function drawCases() {
  const list = get("case-options");
  list.replaceChildren();
  const query = get("case-search").value.toLowerCase();
  const matches = [...protectionSource.cases.keys()].filter(id => id.toLowerCase().includes(query)).sort(codePointOrder);
  const shown = matches.slice(0, 80);
  function updateCount() {
    get("selection-count").textContent = selected.size + " selected · " + shown.length + " of " + matches.length +
      " matches shown." + (matches.length > shown.length ? " Refine the search to see more." : "");
    get("save-list").disabled = !selected.size;
  }
  for (const id of shown) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = selected.has(id);
    input.addEventListener("change", () => {
      if (input.checked) selected.add(id); else selected.delete(id);
      updateCount();
    });
    label.append(input, document.createTextNode(id));
    list.append(label);
  }
  updateCount();
}
get("protect").addEventListener("click", () => {
  get("case-search").value = "";
  drawCases();
  get("picker").showModal();
  get("case-search").focus();
});
get("case-search").addEventListener("input", drawCases);
get("close-picker").addEventListener("click", () => get("picker").close());
get("save-list").addEventListener("click", () => {
  const ids = [...selected].sort(codePointOrder);
  const cases = Object.fromEntries(ids.map(id => [id, protectionSource.cases.get(id)]));
  const policy = {version: 1, ...protectionSource.scope, cases};
  download(JSON.stringify(policy, null, 2) + "\n", "application/json", "protected-cases.json");
});
