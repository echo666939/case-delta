"use strict";
const get = id => document.getElementById(id);
const assets = JSON.parse(get("assets").textContent);
const files = ["baseline", "candidate"];
const runs = new Map(), problems = new Map();
let output = "", returnFocus, protectionSource;
let policy = null;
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
  const hasFile = Boolean(get("policy-file").files[0]);
  get("clear-policy").hidden = !hasFile;
  get("demo").disabled = hasFile && policy?.format !== "aya-demo";
  if (problems.size) return message(problems.values().next().value, true);
  if (hasFile && !policy) return message("Reading protection file…");
  if (policy?.format === "aya-demo") return message("Choose Open example to check this demo protection file.");
  if (files.some(id => get(id).files[0] && !runs.has(id))) return message("Reading local files…");
  if (runs.size < 2) return message("Choose both files to compare them.");
  const a = runs.get("baseline"), b = runs.get("candidate");
  if (a.format !== b.format) return message("Choose two files with the same format.", true);
  if (policy && policy.format !== (a.format === "lm" ? "lm-eval" : "native"))
    return message("The protection file belongs to a different input format.", true);
  if (a.format === "lm") {
    get("choices").hidden = false;
    const common = [...a.groups.keys()].filter(name => b.groups.has(name)).sort();
    const filter = get("filter"), metric = get("metric");
    setChoices(filter, common, "Select a filter");
    if (policy) {
      if (!common.includes(policy.filter)) return message("The saved filter is missing from a run.", true);
      filter.value = policy.filter;
      filter.disabled = true;
    }
    const left = a.groups.get(filter.value), right = b.groups.get(filter.value);
    const names = left && right ? [...left.metrics].filter(name => right.metrics.has(name)).sort() : [];
    setChoices(metric, names, "Select a metric");
    if (policy) {
      if (!names.includes(policy.metric)) return message("The saved metric is missing or non-binary in a run.", true);
      metric.value = policy.metric;
      metric.disabled = true;
    }
    if (!common.length) return message("The two logs have no common filter.", true);
    if (!filter.value) return message("Select the filter to compare.");
    if (!names.length) return message("This filter has no shared metric with a binary score on every row.", true);
    if (!metric.value) return message("Select the metric to compare.");
  }
  get("compare").disabled = false;
  message(policy ? "Ready to check " + Object.keys(policy.cases).length + " protected cases." : "Ready to compare.");
}
get("policy-file").addEventListener("change", async () => {
  const file = get("policy-file").files[0];
  policy = null;
  problems.delete("policy");
  refresh();
  if (!file) return;
  try {
    const parsed = await readProtection(file);
    if (get("policy-file").files[0] === file) policy = parsed;
  } catch (error) {
    if (get("policy-file").files[0] === file) problems.set("policy", error.message);
  }
  refresh();
});
get("clear-policy").addEventListener("click", () => {
  get("policy-file").value = "";
  get("policy-file").dispatchEvent(new Event("change"));
  get("policy-file").focus();
});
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
function renderReport(r, baseline, candidate, note, guard) {
  const count = n => n.toLocaleString("en-US");
  const pct = n => (100 * n / r.cases).toFixed(2);
  const changes = JSON.stringify({regressed: r.regressed, fixed: r.fixed})
    .replaceAll("<", "\\u003c").replaceAll(">", "\\u003e").replaceAll("&", "\\u0026");
  let protection = "";
  if (guard) {
    const failures = guard.failed.map(id => "<li><code>" + htmlText(id) + "</code></li>").join("");
    protection = '<section class="panel panel-head"><h2>Protected cases</h2><p>' +
      guard.passed + " of " + guard.total + " passed.</p>" +
      (failures ? "<details open><summary>Failed protected IDs</summary><ul>" + failures + "</ul></details>" : "") + "</section>";
  }
  const fields = {total: count(r.cases), before: count(r.baseline_passed), after: count(r.candidate_passed),
    baseline: htmlText(baseline), candidate: htmlText(candidate),
    baseline_rate: pct(r.baseline_passed), candidate_rate: pct(r.candidate_passed),
    delta: (r.delta_pp >= 0 ? "+" : "") + r.delta_pp.toFixed(2),
    fixed: count(r.fixed.length), regressed: count(r.regressed.length),
    changed: count(r.fixed.length + r.regressed.length), both_passed: count(r.both_passed),
    both_failed: count(r.both_failed), changes, protection, note: note ? '<footer class="source">' + htmlText(note) + "</footer>" : ""};
  return assets.template.replace(/\$(\w+)/g, (_, key) => {
    if (!Object.hasOwn(fields, key)) throw Error("Unknown report field: " + key);
    return fields[key];
  });
}
function show(report, names, note, rows, scope, trigger) {
  const guard = policy ? checkProtection(policy, scope, rows) : null;
  output = renderReport(report, ...names, note, guard);
  const cases = new Map();
  for (const [id, row] of rows) {
    if (row.scores.get(scope.metric || "passed")) cases.set(id, row.hash);
  }
  protectionSource = {scope, cases};
  selected.clear();
  get("protect").disabled = !cases.size;
  returnFocus = trigger;
  get("report").srcdoc = output;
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
    const scope = isLm ? {format: "lm-eval", metric, filter} : {format: "native"};
    show(result, files.map(id => get(id).files[0].name), note, b.groups.get(filter).cases, scope, get("compare"));
  } catch (error) { message(error.message, true); }
});
get("demo").addEventListener("click", () => {
  const rows = new Map(Object.entries(assets.demoCandidate).map(([id, passed]) =>
    [id, {hash: null, scores: new Map([["passed", passed]])}]));
  try {
    show(assets.demo, ["Aya Expanse 8B", "Aya Expanse 32B"], assets.demoCredit, rows, {format:"aya-demo"}, get("demo"));
  } catch (error) { message(error.message, true); }
});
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
