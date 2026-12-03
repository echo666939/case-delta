"""A self-contained HTML view of a Case Delta comparison."""

from html import escape
import json
from string import Template
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from case_delta import Report


def html_report(report: "Report", baseline_name: str, candidate_name: str, note: str = "",
                *, protection: dict | None = None) -> str:
    total = report["cases"]
    before, after = report["baseline_passed"], report["candidate_passed"]
    changes = json.dumps({key: report[key] for key in ("regressed", "fixed")})
    # JSON is embedded in an HTML raw-text element. Escape tag delimiters even
    # when they occur inside a JSON string.
    changes = changes.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    guard = ""
    if protection:
        failures = "".join(f"<li><code>{escape(i)}</code></li>" for i in protection["failed"])
        guard = (f'<section class="panel panel-head"><h2>Protected cases</h2>'
                 f'<p>{protection["passed"]} of {protection["total"]} passed.</p>'
                 + (f'<details><summary>Failed protected IDs</summary><ul>{failures}</ul></details>'
                    if failures else "") + "</section>")
    return PAGE.substitute(
        protection=guard,
        total=f"{total:,}", baseline=escape(baseline_name), candidate=escape(candidate_name),
        before=f"{before:,}", after=f"{after:,}",
        baseline_rate=f"{100 * before / total:.2f}", candidate_rate=f"{100 * after / total:.2f}",
        delta=f"{report['delta_pp']:+.2f}", fixed=f"{len(report['fixed']):,}",
        regressed=f"{len(report['regressed']):,}", changed=f"{len(report['fixed']) + len(report['regressed']):,}",
        both_passed=f"{report['both_passed']:,}", both_failed=f"{report['both_failed']:,}", changes=changes,
        note=f'<footer class="source">{escape(note)}</footer>' if note else "",
    )


PAGE = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Run comparison · Case Delta</title>
<style>
* {box-sizing:border-box}
:root {color-scheme:light; --ink:#19251f; --muted:#516257; --line:#d5ded5; --green:#216743; --red:#9a3728}
body {margin:0;color:var(--ink);background:#f3f5ef;font:16px/1.5 "Segoe UI",system-ui,sans-serif}
main,.mast {max-width:980px;margin:auto;padding:0 30px}
.top {background:#17291e;color:#f5fbf3}
.mast {height:60px;display:flex;align-items:center;gap:10px;font-size:19px;font-weight:650}
.brand-mark {border:1px solid #92b3a0;border-radius:5px;width:29px;height:29px;display:grid;place-items:center;color:#d5f6c6;font:22px/1 Georgia,serif}
main {padding-top:34px;padding-bottom:42px}
h1,h2,p {margin:0}
h1 {font:normal clamp(36px,6vw,56px)/1.1 Georgia,serif;letter-spacing:-.04em}
h2 {font-size:21px;line-height:1.2;letter-spacing:-.025em}
.intro {color:var(--muted);margin:8px 0 20px}
.intro strong {white-space:nowrap}
.scores {display:grid;grid-template-columns:1fr 1fr;background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.score {padding:18px 23px;min-width:0}
.score + .score {border-left:1px solid var(--line)}
.run {font-weight:650;font-size:14px}
.filename {font:12px/1.5 Consolas,monospace;color:var(--muted);overflow-wrap:anywhere}
.rate {font-size:clamp(27px,5vw,40px);line-height:1.2;font-weight:650;letter-spacing:-.055em;font-variant-numeric:tabular-nums;margin:7px 0 2px}
.count,.unchanged,.range {font-size:14px;color:var(--muted)}
.bar {height:4px;background:#e6ebe6;border-radius:4px;margin-top:12px;overflow:hidden}
.bar span {display:block;height:100%;background:#84948a}
.score + .score .bar span {background:#34784e}
.unchanged {margin:11px 0 27px}
.panel {background:white;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.panel-head {padding:21px 22px 15px}
.tools {display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-top:13px}
.filters {display:flex;gap:4px;flex-wrap:wrap}
button,input {font:inherit}
button {background:#fff;color:var(--ink);border:1px solid var(--line);border-radius:6px;cursor:pointer;padding:7px 11px;font-size:14px}
button[aria-pressed="true"] {background:#264d35;color:white;border-color:#264d35}
button:disabled {color:#78857d;background:#f4f6f2;cursor:default}
button:focus-visible,input:focus-visible {outline:3px solid #447bc6;outline-offset:2px}
input {border:1px solid #a8b6aa;color:var(--ink);border-radius:6px;padding:7px 10px;font-size:14px;width:200px;max-width:100%}
table {border-collapse:collapse;width:100%;font-size:14px;text-align:left}
th,td {padding:9px 22px;border-top:1px solid #e2e8df}
th {background:#f5f7f3;color:var(--muted);font-size:12px}
td:first-child {font:14px/1.4 Consolas,"Liberation Mono",monospace;overflow-wrap:anywhere}
td:last-child {width:135px}
.result {font-weight:600}.regressed {color:var(--red)}.fixed {color:var(--green)}
.empty {padding:18px 22px}
.foot {border-top:1px solid var(--line);padding:11px 22px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.pager {display:flex;gap:5px}
.source {color:var(--muted);font-size:13px;padding:17px 0;overflow-wrap:anywhere}
[hidden] {display:none!important}
@media(max-width:620px) {
 main,.mast {padding-left:16px;padding-right:16px}
 main {padding-top:23px}.mast {height:48px}
 .score {padding:12px}.panel-head,.foot {padding:14px}
 th,td {padding:9px 14px}td:last-child {width:98px}
 .tools input {width:100%}.unchanged {margin-bottom:18px}
 .intro {font-size:14px}.filters button {padding:7px;font-size:13px}
}
@media print {.top {background:white;color:black}.filters,input,.pager {display:none}}
</style></head>
<body><header class="top"><div class="mast"><span class="brand-mark" aria-hidden="true">Δ</span>Case Delta</div></header>
<main>
<h1>Run comparison</h1>
<p class="intro">$total matched cases · Pass rate change <strong>$delta pp</strong></p>
<div class="scores" aria-label="Pass rates">
 <div class="score"><div class="run">Baseline</div><div class="filename">$baseline</div>
 <div class="rate">$baseline_rate%</div><div class="count">$before of $total passed</div>
 <div class="bar" aria-hidden="true"><span style="width:$baseline_rate%"></span></div></div>
 <div class="score"><div class="run">Candidate</div><div class="filename">$candidate</div>
 <div class="rate">$candidate_rate%</div><div class="count">$after of $total passed</div>
 <div class="bar" aria-hidden="true"><span style="width:$candidate_rate%"></span></div></div>
</div>
<p class="unchanged">$both_passed passed both runs · $both_failed failed both runs</p>
$protection
<section class="panel" aria-labelledby="changes-heading">
 <div class="panel-head"><h2 id="changes-heading">Changed cases</h2>
 <div class="tools"><div class="filters" role="group" aria-label="Outcome">
 <button type="button" data-kind="all" aria-pressed="true">All changes · $changed</button>
 <button type="button" data-kind="regressed" aria-pressed="false">Regressed · $regressed</button>
 <button type="button" data-kind="fixed" aria-pressed="false">Fixed · $fixed</button>
 </div><input type="search" id="search" aria-label="Search case IDs" placeholder="Search case IDs"></div></div>
 <noscript><p class="empty">Enable JavaScript to search and browse the case list.</p></noscript>
 <table id="table" aria-label="Changed cases"><thead><tr><th scope="col">Case ID</th><th scope="col">Outcome</th></tr></thead><tbody></tbody></table>
 <p id="empty" class="empty" hidden></p>
 <div class="foot"><span class="range" id="range" role="status"></span>
 <div class="pager" id="pager" hidden><button id="prev" type="button">Previous</button><button id="next" type="button">Next</button></div></div>
</section>$note</main>
<script id="changes-data" type="application/json">$changes</script>
<script>
"use strict";
const changes = JSON.parse(document.getElementById("changes-data").textContent);
const labels = {regressed:"Regressed", fixed:"Fixed"};
const entries = Object.entries(changes).flatMap(([kind, ids]) => ids.map(id => ({id, kind})));
const search = document.getElementById("search");
const buttons = Array.from(document.querySelectorAll("[data-kind]"));
const pageSize = 50;
let kind = "all", page = 0, matching = entries;
function render() {
  const start = page * pageSize, end = Math.min(start + pageSize, matching.length);
  const body = document.querySelector("tbody");
  body.replaceChildren();
  for (const item of matching.slice(start, end)) {
    const row = body.insertRow();
    row.insertCell().textContent = item.id;
    const result = row.insertCell();
    result.className = "result " + item.kind;
    result.textContent = labels[item.kind];
  }
  document.getElementById("table").hidden = matching.length === 0;
  const empty = document.getElementById("empty");
  empty.hidden = matching.length > 0;
  empty.textContent = entries.length ? "No case IDs match these filters." : "No cases changed outcome.";
  document.getElementById("range").textContent = matching.length
    ? "Showing " + (start + 1) + "–" + end + " of " + matching.length : "0 matching cases";
  document.getElementById("pager").hidden = matching.length <= pageSize;
  document.getElementById("prev").disabled = page === 0;
  document.getElementById("next").disabled = end === matching.length;
}
function applyFilters() {
  const query = search.value.toLowerCase();
  matching = entries.filter(item => (kind === "all" || item.kind === kind) && item.id.toLowerCase().includes(query));
  page = 0;
  render();
}
for (const button of buttons) {
  button.addEventListener("click", () => {
    kind = button.dataset.kind;
    buttons.forEach(other => other.setAttribute("aria-pressed", String(other === button)));
    applyFilters();
  });
}
search.addEventListener("input", applyFilters);
document.getElementById("prev").addEventListener("click", () => {page--; render()});
document.getElementById("next").addEventListener("click", () => {page++; render()});
render();
</script></body></html>""")
