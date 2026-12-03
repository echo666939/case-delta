# Replay two AggieFlow releases

AggieFlow publishes the per-question outcomes behind its release score. Across the same 179 questions, the original release passed 148 and the final release passed 162. **21 questions improved, seven regressed, 141 passed both runs and ten failed both.** These are Case Delta's replay of two historical runs from AggieFlow, with the model and retrieval mode held constant across the published logs. [Source files at the tested revision](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/tree/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/results) · [AggieFlow evaluation report](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/blob/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/RESULTS.md)

| Prefix | Logged commit | Cases | Passed |
| --- | --- | ---: | ---: |
| `release` | `8d659b9` | 179 | 148 |
| `release-final` | `ae6f39a` | 179 | 162 |

## Reproduce or check the next change

From a Case Delta checkout, point these commands at the other project's `eval/results` directory. Each command creates a new file containing only public question IDs and boolean outcomes.

```sh
python examples/aggieflow/prepare.py path/to/eval/results release before.jsonl
python examples/aggieflow/prepare.py path/to/eval/results release-final after.jsonl
python case_delta.py before.jsonl after.jsonl --format html -o comparison.html
```

Open the same two JSONL files in the [offline browser app](https://github.com/echo666939/case-delta/releases/download/v0.4.1/case-delta.html). Choose **Protect cases**, select the candidate cases you want to keep passing and save the list. When a later single-pass run is available, prepare its shards as `next.jsonl`. Compare `after.jsonl` and `next.jsonl` with **Check a saved protection file** in the browser, or run:

```sh
python case_delta.py after.jsonl next.jsonl --protect protected-cases.json
```

The historical comparison used four shards per side. The separate `release-rerun` files include repeated questions and cover a subset. The preparation script refuses repeated IDs. Use [AggieFlow's own comparison](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/blob/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/compare.py) for averaged repetitions, per-grader metrics and paired intervals. This replay used existing score files and did not call a model or reproduce the requested newer run in [AggieFlow #143](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/issues/143).
