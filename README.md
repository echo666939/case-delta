# Case Delta

See which benchmark cases improved or regressed between two runs. Compare your own JSONL or read `lm-evaluation-harness --log_samples` output directly, in a browser or with the Python CLI. [简体中文](README.zh-CN.md)

**[Download the offline browser app](https://github.com/echo666939/case-delta/releases/latest/download/case-delta.html)** and open the file in a modern browser. Choose two local logs or click **Open example**. The app detects the format and lists compatible filters and binary metrics. **Save HTML report** exports the counts, filenames and changed case IDs. The input logs stay on your device.

**Read a real comparison on GitHub.** On SWE-bench Verified, Qwen3-Coder-480B solved 90 more cases overall than 30B with OpenHands. It still missed 11 cases the smaller model solved. [Explore the 11 regressions and 101 gains](examples/swebench/cases.md) · [Reproduce from the published results](examples/swebench/)

On 410 English computer science questions from MMLU-ProX, a published Aya Expanse 32B run scored 14.15 percentage points higher than the 8B run. **92 cases improved and 34 previously correct answers regressed.** Open the report to see the case IDs behind the change. [Data and reproduction](case_delta_data/README.md)

[Download the example HTML report](https://github.com/echo666939/case-delta/releases/download/v0.4.1/aya-comparison.html) · [Download the single-file CLI](https://github.com/echo666939/case-delta/releases/download/v0.4.1/case-delta.pyz)

![Case Delta comparing Aya Expanse 8B and 32B, with pass rates and filters for 34 regressions and 92 fixes](docs/report-preview.png)

## Use the CLI

Download `case-delta.pyz` from the link above and use Python 3.10+. The demo data travels with it.

```sh
python case-delta.pyz --demo --format html -o report.html
```

Open `report.html` in a browser. Search IDs, filter fixes or regressions, and page through results offline. You can send the HTML file to someone who has no Python installation.

From a source checkout, use `python case_delta.py` in place of `python case-delta.pyz`.

## Compare lm-eval logs

Pass one `samples_*.jsonl` file per run for the same task. Select a per-case binary metric such as `acc` or `exact_match`. If the logs contain multiple filters, select one by name. [Upstream logging options](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/interface.md)

```sh
python case-delta.pyz old.jsonl new.jsonl --metric exact_match --filter custom-extract --format html -o review.html
```

Case Delta pairs rows by `doc_id` and checks their logged `doc_hash`. It reports an error for missing IDs, changed hashes or ambiguous filters. The selected scores must be booleans or numeric 0/1. Older logs without document hashes and aggregate-only result files are unsupported. Reports include case IDs and outcomes. Prompts, responses and targets stay out of the report.

## Compare results from any harness

Write one UTF-8 JSON object per line in each file. Use a unique string `id` and a boolean `passed`. The files may have different row orders. Both must contain the same set of case IDs.

If your suite evolves, check what each ID meant in both runs. On AggieFlow, 11 of 21 newly passing IDs had edited question definitions. The example reconstructs both versions and lists which cases can be compared. [Replay the two releases](examples/aggieflow/)

```jsonl
{"id":"csv/quoted-comma","passed":true}
{"id":"csv/escaped-quote","passed":false}
```

```sh
python case-delta.pyz baseline.jsonl candidate.jsonl
python case-delta.pyz baseline.jsonl candidate.jsonl --format json -o changes.json
```

Markdown shows the first 20 IDs in each outcome by default. Set `--limit N` to change that. JSON includes the full sorted lists, both pass counts and the percentage-point change. A pair of four-case inputs is included in [examples](examples).

## Use in GitHub Actions

### Protect selected cases on your next change

Open a comparison in the offline app. Choose **Protect cases**, select the IDs the candidate must keep passing, and **Save protection file**. Keep `protected-cases.json` with your evaluation.

For the next change, choose your new baseline and candidate, expand **Check a saved protection file**, and select that JSON file. The report shows how many protected cases passed and lists failures, including cases that failed in both runs. Downloading the HTML keeps this verdict in the report. You can run the same check from a terminal:

```sh
python case-delta.pyz baseline.jsonl candidate.jsonl --protect protected-cases.json
```

Every selected case must pass in the candidate, even if it already failed in the baseline. Other regressions still appear in the report. Missing cases or changed lm-eval document hashes invalidate the comparison. An lm-eval file remembers its metric and filter. For native JSONL, use stable IDs within the same suite. Lists from **Open example** are scoped to `--demo`. [Worked example with two Django cases](examples/swebench/#protect-a-fixed-case-on-the-next-run)

### Add the check to a workflow

Add this step after your workflow produces both files, on a runner with Python 3.10+ available as `python`. Paths are relative to the checked-out workspace. Use the optional `metric` and `filter` inputs for lm-eval logs.

```yaml
- name: Compare evaluation results
  uses: echo666939/case-delta@v0.4.1
  with:
    baseline: results/baseline.jsonl
    candidate: results/candidate.jsonl
    protect: eval/protected-cases.json
```

The action writes a Markdown job summary even when a protected case fails. To gate on every regression, set `fail-on-regression: 'true'` or use `--fail-on-regression` in the CLI. Both gates can run together.

| Exit | Meaning |
| --- | --- |
| 0 | Valid comparison |
| 1 | A protected candidate case failed, or the enabled all-regressions gate failed |
| 2 | Invalid inputs, options, or report destination |

## Development

If you try this on a project, you can [share a run or request help](https://github.com/echo666939/case-delta/issues/new?template=project-run.yml) using a public workflow link or a short description. A later run can go in the same thread.

```sh
python -m unittest discover -s tests -v
node --test tests/browser_compare.test.cjs
python scripts/build_release.py case-delta.pyz
python scripts/build_browser.py case-delta.html
```

For an unsupported result format, [open an issue](https://github.com/echo666939/case-delta/issues) with a tiny anonymized baseline, candidate and the change you expect to see. Software is [MIT licensed](LICENSE). The bundled evaluation data uses [CC BY 4.0](case_delta_data/README.md).
