"use strict";

const metadata = new Set(["doc_id", "doc", "filter", "metrics", "doc_hash", "prompt_hash",
  "target_hash", "target", "arguments", "resps", "filtered_resps"]);
const printable = value => typeof value === "string" && value.trim() !== "" &&
  !/[\p{C}\p{Z}]/u.test(value.replaceAll(" ", ""));

// JSON.parse rounds numeric tokens. Keep their original spelling for document
// IDs and binary scores, and reject duplicate keys before they can be discarded.
function numericTokens(line) {
  const tokens = /"(?:\\.|[^"\\])*"(?:\s*:)?|[{}\[\]]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g;
  const stack = [], numbers = new Map();
  let field;
  for (const [token] of line.matchAll(tokens)) {
    if (token === "{") stack.push(new Set());
    else if (token === "[") stack.push(null);
    else if (token === "}" || token === "]") stack.pop();
    else if (token[0] === '"' && token.endsWith(":")) {
      const key = JSON.parse(token.slice(0, -1));
      const keys = stack[stack.length - 1];
      if (keys.has(key)) throw Error("Duplicate JSON object key.");
      keys.add(key);
      if (stack.length === 1) field = key;
    } else if (stack.length === 1 && token[0] !== '"') numbers.set(field, token);
  }
  return numbers;
}

function binary(value, raw) {
  if (typeof value === "boolean") return value;
  if ((value !== 0 && value !== 1) || !raw) return undefined;
  const [mantissa, exponent = "0"] = raw.split(/e/i);
  const [whole, fraction = ""] = mantissa.replace("-", "").split(".");
  const digits = (whole + fraction).replace(/^0+/, "");
  if (!digits) return false;
  if (!mantissa.startsWith("-") && /^10*$/.test(digits) &&
      Number(exponent) === fraction.length - digits.length + 1) return true;
  return undefined;
}

function ingest(run, line, lineNo) {
  try {
    let row;
    try { row = JSON.parse(line); } catch { throw Error("Invalid JSON."); }
    if (!row || Array.isArray(row) || typeof row !== "object") throw Error("Expected a JSON object.");
    const format = Object.hasOwn(row, "id") && Object.hasOwn(row, "passed") ? "native" : "lm";
    if (run.format && run.format !== format) throw Error("Mixed input formats.");
    run.format = format;
    let id, filter = "", hash = null, scores;
    if (format === "native") {
      if (!printable(row.id) || typeof row.passed !== "boolean")
        throw Error("Expected a printable string id and boolean passed.");
      id = row.id;
      scores = new Map([["passed", row.passed]]);
    } else {
      const numbers = numericTokens(line);
      const rawId = numbers.get("doc_id");
      if (!rawId || !/^(?:-?0|[1-9]\d*)$/.test(rawId))
        throw Error("Expected a non-negative integer doc_id. For native JSONL use id and passed.");
      if (!printable(row.filter)) throw Error("Missing or invalid lm-eval filter name.");
      id = rawId === "-0" ? "0" : rawId;
      filter = row.filter;
      hash = typeof row.doc_hash === "string" && row.doc_hash.trim() ? row.doc_hash : null;
      scores = new Map();
      const names = Object.hasOwn(row, "metrics") ? row.metrics : Object.keys(row);
      if (Array.isArray(names) && names.every(name => typeof name === "string")) {
        for (const name of names) {
          if (!printable(name) || metadata.has(name) || !Object.hasOwn(row, name)) continue;
          const value = binary(row[name], numbers.get(name));
          if (value !== undefined) scores.set(name, value);
        }
      }
    }
    if (!run.groups.has(filter)) run.groups.set(filter, {cases: new Map(), metrics: new Set(scores.keys())});
    const group = run.groups.get(filter);
    if (group.cases.has(id)) throw Error("Repeated case ID within the same run and filter.");
    for (const metric of group.metrics) if (!scores.has(metric)) group.metrics.delete(metric);
    group.cases.set(id, {hash, scores});
  } catch (error) {
    throw Error("Line " + lineNo + ": " + error.message);
  }
}

async function readRun(file) {
  const run = {format: "", groups: new Map()};
  const reader = file.stream().pipeThrough(new TextDecoderStream("utf-8", {fatal: true})).getReader();
  let pending = "", lineNo = 0;
  function accept(line) {
    lineNo++;
    if (line.trim()) ingest(run, line, lineNo);
  }
  try {
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      const lines = (pending + value).split("\n");
      pending = lines.pop();
      for (const line of lines) accept(line);
    }
    if (pending) accept(pending);
  } catch (error) {
    await reader.cancel().catch(() => {});
    if (error instanceof TypeError) throw Error("Could not decode this file as UTF-8.");
    throw error;
  } finally { reader.releaseLock(); }
  if (!run.format) throw Error("This file contains no cases.");
  return run;
}

function codePointOrder(left, right) {
  let a = 0, b = 0;
  while (a < left.length && b < right.length) {
    const x = left.codePointAt(a), y = right.codePointAt(b);
    if (x !== y) return x - y;
    a += x > 0xffff ? 2 : 1;
    b += y > 0xffff ? 2 : 1;
  }
  return (left.length - a) - (right.length - b);
}

function compareRuns(before, after, filter, metric) {
  if (before.format !== after.format) throw Error("Choose two files with the same format.");
  const left = before.groups.get(filter), right = after.groups.get(filter);
  if (!left || !right) throw Error("Choose a filter present in both runs.");
  if (!left.metrics.has(metric) || !right.metrics.has(metric))
    throw Error("Choose a metric that is binary on every selected row of both runs.");
  if (left.cases.size !== right.cases.size) throw Error("The two runs contain different case IDs.");
  const fixed = [], regressed = [];
  let baseline = 0, candidate = 0;
  for (const [id, a] of left.cases) {
    const b = right.cases.get(id);
    if (!b) throw Error("The two runs contain different case IDs.");
    if (before.format === "lm" && (!a.hash || !b.hash || a.hash !== b.hash))
      throw Error("Case " + id + " has a missing or different doc_hash. Check the task and dataset.");
    const first = a.scores.get(metric), second = b.scores.get(metric);
    baseline += Number(first);
    candidate += Number(second);
    if (first && !second) regressed.push(id);
    if (!first && second) fixed.push(id);
  }
  const cases = left.cases.size;
  return {cases, baseline_passed: baseline, candidate_passed: candidate,
    both_passed: baseline - regressed.length, both_failed: cases - baseline - fixed.length,
    delta_pp: Number((100 * (candidate - baseline) / cases).toFixed(6)),
    regressed: regressed.sort(codePointOrder), fixed: fixed.sort(codePointOrder)};
}

async function readProtection(file) {
  let text;
  try { text = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer()); }
  catch { throw Error("Could not read the protection file as UTF-8."); }
  let policy;
  try { policy = JSON.parse(text); } catch { throw Error("Invalid JSON in the protection file."); }
  if (!policy || Array.isArray(policy) || typeof policy !== "object" ||
      numericTokens(text).get("version") !== "1") throw Error("Expected a version 1 protection file.");
  const lm = policy.format === "lm-eval";
  if (!lm && !["native", "aya-demo"].includes(policy.format)) throw Error("Unknown protection file format.");
  const keys = lm ? ["version","format","cases","metric","filter"] : ["version","format","cases"];
  if (Object.keys(policy).length !== keys.length || !keys.every(key => Object.hasOwn(policy,key)))
    throw Error("Unexpected or missing protection file fields.");
  if (lm && (!printable(policy.metric) || !printable(policy.filter))) throw Error("Invalid saved metric or filter.");
  if (!policy.cases || Array.isArray(policy.cases) || typeof policy.cases !== "object" || !Object.keys(policy.cases).length)
    throw Error("The protection file must include at least one case.");
  for (const [id, hash] of Object.entries(policy.cases)) {
    if (!printable(id)) throw Error("Invalid protected case ID.");
    if (lm ? typeof hash !== "string" || !hash.trim() : hash !== null) throw Error("Invalid protected case hash.");
  }
  return policy;
}

function checkProtection(policy, scope, rows) {
  if (policy.format !== scope.format) throw Error("The protection file belongs to a different input format.");
  if (policy.metric !== scope.metric || policy.filter !== scope.filter)
    throw Error("The saved filter or metric differs from this comparison.");
  const ids = Object.keys(policy.cases);
  const failed = [];
  for (const id of ids) {
    const row = rows.get(id);
    if (!row) throw Error("Protected case is absent: " + id);
    if (scope.format === "lm-eval" && policy.cases[id] !== row.hash)
      throw Error("The doc_hash for case " + id + " differs from the protection file.");
    if (!row.scores.get(scope.metric || "passed")) failed.push(id);
  }
  return {total: ids.length, passed: ids.length - failed.length, failed: failed.sort(codePointOrder)};
}

if (typeof module !== "undefined") module.exports = {readRun, compareRuns, readProtection, checkProtection};
