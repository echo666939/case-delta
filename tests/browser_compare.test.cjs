const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readRun, compareRuns, readProtection, checkProtection } = require("../browser/compare.js");

const read = text => readRun(new Blob([text]));
const sample = (id, score, extra = "") =>
  '{"doc_id":'+id+',"doc_hash":"same","filter":"default","acc":'+score+extra+'}';

test("compares reordered native IDs, a UTF-8 BOM, and a row crossing stream chunks", async () => {
  const a = await read('\ufeff{"id":"🧪","passed":false,"ignored":"' + "x".repeat(100000) +
    '"}\r\n{"id":"A","passed":true}\n');
  const b = await read('{"id":"A","passed":false}\n{"id":"🧪","passed":true}');
  assert.deepEqual(compareRuns(a,b,"","passed"), {cases:2, baseline_passed:1, candidate_passed:1,
    both_passed:0,both_failed:0,delta_pp:0,regressed:["A"],fixed:["🧪"]});
});

test("preserves big lm-eval document IDs, exact binary scores and filters", async () => {
  const large = "9007199254740993";
  const a = await read(sample(large,"10e-1",',"metrics":["acc"],"resps":[["1.0", {"acc":0}]]') +
    "\n" + sample(large,"false").replace('"default"', '"other"'));
  const b = await read(sample(large,"-0e20"));
  assert.deepEqual(compareRuns(a,b,"default","acc").regressed,[large]);
  for (const value of ["1e-400","1.00000000000000001","0.99999999999999999","2","null",'"1"']) {
    const invalid = await read(sample(large,value));
    assert.throws(() => compareRuns(a,invalid,"default","acc"),/binary/);
  }
});

test("refuses different tasks, duplicate cases, missing hashes, invalid JSON or encoding", async () => {
  const a = await read(sample(9,"true"));
  const other = await read(sample(10,"true"));
  assert.throws(() => compareRuns(a,other,"default","acc"),/different case IDs/);
  for (const hash of ["other",""]) {
    const b = await read(sample(9,"false").replace("same",hash));
    assert.throws(() => compareRuns(a,b,"default","acc"),/doc_hash/);
  }
  await assert.rejects(read(sample(9,"true")+"\n"+sample(9,"false")),/Line 2: Repeated/);
  await assert.rejects(read(sample(9,"true",',"acc":false')),/Duplicate JSON/);
  await assert.rejects(read(sample("1.0","false")),/doc_id/);
  await assert.rejects(read('{"doc_id":"secret private input"'),e=> !e.message.includes("secret") && /Invalid JSON/.test(e.message));
  await assert.rejects(readRun(new Blob([new Uint8Array([255])])),/UTF-8/);
  await assert.rejects(read(" \n"),/no cases/);
});

test("exposes only binary metrics present on every selected row", async () => {
  const a = await read(sample(1,"true",',"extra":true,"metrics":["acc"]') + "\n" +
    sample(2,"false",',"acc_norm":true,"metrics":["acc","acc_norm"]'));
  assert.deepEqual([...a.groups.get("default").metrics],["acc"]);
  const b = await read(sample(1,"false")+"\n"+sample(2,"true"));
  assert.deepEqual(compareRuns(a,b,"default","acc").fixed,["2"]);
});

test("loads a v1 native selection and reports a persistent failure separately from changes", async () => {
  const run = await read('{"id":"pass","passed":true}\n{"id":"__proto__","passed":false}');
  const policy = await readProtection(new Blob(['\ufeff{"version":1,"format":"native","cases":{"pass":null,"__proto__":null}}']));
  const rows = run.groups.get("").cases;
  assert.deepEqual(checkProtection(policy, {format:"native"}, rows), {total:2,passed:1,failed:["__proto__"]});
  assert.deepEqual(compareRuns(run, run, "", "passed").regressed, []);
  assert.throws(() => checkProtection(policy, {format:"aya-demo"}, rows), /different input format/);
  rows.delete("pass");
  assert.throws(() => checkProtection(policy, {format:"native"}, rows), /absent/);
});

test("checks saved document identity, metric and filter on later lm-eval runs", async () => {
  const run = await read(sample(9,"true"));
  const rows = run.groups.get("default").cases;
  const scope = {format:"lm-eval",metric:"acc",filter:"default"};
  const policy = await readProtection(new Blob([JSON.stringify({version:1,...scope,cases:{"9":"same"}})]));
  assert.deepEqual(checkProtection(policy,scope,rows), {total:1,passed:1,failed:[]});
  assert.throws(() => checkProtection(policy,{...scope,metric:"other"},rows),/filter or metric/);
  assert.throws(() => checkProtection(policy,{...scope,filter:"other"},rows),/filter or metric/);
  rows.get("9").hash = "changed";
  assert.throws(() => checkProtection(policy,scope,rows),/doc_hash/);
});

test("refuses malformed protection files using the same schema as the CLI", async () => {
  const valid = '{"version":1,"format":"native","cases":{"id":null}}';
  const invalid = [valid.replace("1,","1.0,"), valid.replace("1,","true,"),
    valid.replace('"id":null','"id":null,"id":null'), valid.replace('"id":null',''),
    valid.replace('"id":null','"id":"hash"'), valid.replace('"cases":','"unexpected":null,"cases":'),
    valid.replace('"native"','"lm-eval"'), '{"version":'];
  for (const value of invalid) await assert.rejects(readProtection(new Blob([value])));
  await assert.rejects(readProtection(new Blob([new Uint8Array([255])])), /UTF-8/);
});
