# Compare AggieFlow releases when the questions change

AggieFlow's published releases contain 179 matching question IDs. Thirteen of those IDs changed definition between the logged commits. When the comparison is restricted to the 166 unchanged definitions, **10 questions start passing and seven stop passing**. Eleven of the 21 gains in the raw logs occurred on edited questions. Both runs used the same logged model and retrieval mode. [Published scores](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/tree/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/results) · [Changes between the logged commits](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/compare/8d659b9...ae6f39a)

| Questions compared | Cases | Passed before | Passed after | Newly passing | Newly failing |
| --- | ---: | ---: | ---: | ---: | ---: |
| All matching IDs | 179 | 148 | 162 | 21 | 7 |
| Matching file name and full question definition | 166 | 148 | 151 | 10 | 7 |

## Reproduce from the published logs

Use a local AggieFlow checkout with Git history and Python 3.10+. Run these commands in the Case Delta checkout. The example reads local files and Git objects. It requires no model calls or account.

```sh
python examples/aggieflow/plan_rerun.py path/to/aggieflow historical --baseline release --candidate-results release-final
python case_delta.py historical/paired-baseline.jsonl historical/paired-candidate.jsonl --format html -o comparison.html
```

Open the two generated JSONL files in the offline browser app to choose **Protect cases** and save the IDs you want to keep passing. The comparison includes only questions with matching definitions. The excluded IDs are in `historical/changed.txt`. The helper compares the complete JSON record, including tags, and its file name because the scorer uses file names to infer default tools. It checks the logged model and retrieval mode when comparing recorded runs. [Offline browser app](https://github.com/echo666939/case-delta/releases/download/v0.4.1/case-delta.html) · [Upstream scorer](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/blob/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/score.py)

## Prepare the next run

From the same Case Delta checkout, point the helper at the AggieFlow commit you plan to evaluate. It compares that commit's questions to the definitions at the commit logged in the four `release-final` shards.

```sh
python examples/aggieflow/plan_rerun.py path/to/aggieflow next-run
```

At `08db6aa`, the four `paired-partN.txt` files contain **44, 45, 45 and 44** unchanged questions, each in its original shard. They work with the upstream runner's `--ids FILE --repetitions 1`. The remaining lists explain the coverage of the 194 questions at this revision. [Upstream runner](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/blob/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/run_eval.py)

| File | Eligible cases | How to use the result |
| --- | ---: | --- |
| `paired-part1.txt` through `paired-part4.txt` | 178 | Compare with the scores in `paired-baseline.jsonl`. |
| `changed.txt` | 1 | Review the changed answer, source URL and expected tools for `student-rules-kaushalp55-10`. Establish a fresh score for that version of the question. |
| `without-baseline.txt` | 14 | Record first scores for these questions, including 13 library questions. |

The upstream runner skips the remaining question because it carries the `known-gap` tag. If an older protected case moves into `changed.txt`, review its new definition before creating a fresh protection list. Checking the old list reports the missing ID.

When you have **one score per eligible question** in `eval/results/next-partN.jsonl`, use the logged candidate commit for the comparison. If the run covers only the four unchanged lists, use `prepare.py path/to/aggieflow/eval/results next next.jsonl` and compare `next-run/paired-baseline.jsonl` with `next.jsonl`.

```sh
python examples/aggieflow/plan_rerun.py path/to/aggieflow review --candidate-results next
python case_delta.py review/paired-baseline.jsonl review/paired-candidate.jsonl --protect protected-cases.json
```

This example replays published scores and prepares inputs for the rerun requested in AggieFlow. The separate `release-rerun` logs repeat IDs on a subset. AggieFlow's own comparison handles averaged repetitions, per-grader metrics and paired intervals. [Upstream rerun request](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/issues/143) · [Upstream comparison](https://github.com/TAMU-Aggie-Data-Science-Club/fall2026-aggieflow/blob/08db6aa8c360b9ff6ea35edb0d984f79ba959e1a/eval/compare.py)
