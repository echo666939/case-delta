# Did the larger Qwen3-Coder solve every case the smaller one solved?

The Qwen team submitted two OpenHands runs to SWE-bench Verified on August 5, 2025. The 480B run resolved 90 more cases overall, but it missed **11 that the 30B run resolved**, including eight in Django. It also resolved 101 cases that the smaller model missed. [Browse all 112 changed cases on GitHub](cases.md)

| Published run | Resolved on the 500-case leaderboard | Resolved among 499 comparable cases |
| --- | ---: | ---: |
| OpenHands + Qwen3-Coder-30B-A3B-Instruct | 258/500 (51.60%) | 258/499 (51.70%) |
| OpenHands + Qwen3-Coder-480B-A35B-Instruct | 348/500 (69.60%) | 348/499 (69.74%) |

Both submissions list `psf__requests-1142` under `no_logs`. The paired comparison excludes it. Of the other 499, both runs resolved 247 and neither resolved 140. These are comparisons of the teams' published outcomes. They do not isolate a model-size effect or rerun inference.

## Reproduce locally

From the root of a Case Delta checkout, run:

```sh
python examples/swebench/reproduce.py qwen-comparison
```

Use a new or empty output directory. The script downloads two small result manifests, checks their SHA-256 hashes, and uses the shipped Case Delta CLI to compare the paired inputs. Open `qwen-comparison/comparison.html` to filter and search offline. The directory also contains both input JSONL files, the full JSON report and the Markdown case index. To use the released executable, append `--cli path/to/case-delta.pyz`. [Public reproduction workflow](https://github.com/echo666939/case-delta/actions/workflows/swebench.yml)

## Protect a fixed case on the next run

The [example protection file](protected-cases.json) selects two Django cases. Both runs resolved 10097. Only the 480B run resolved 11149. Run the check on the paired output above:

```sh
python case_delta.py qwen-comparison/Qwen3-Coder-30B-A3B.jsonl qwen-comparison/Qwen3-Coder-480B-A35B.jsonl --protect examples/swebench/protected-cases.json
```

The protected check passes with the 480B run as candidate despite 11 regressions elsewhere. Swapping the two inputs returns exit code 1 and names 11149. This replays the same published runs in opposite directions.

## Source records

- [Qwen team's 30B submission](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20250805_openhands-Qwen3-Coder-30B-A3B-Instruct)
- [Qwen team's 480B submission](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20250805_openhands-Qwen3-Coder-480B-A35B-Instruct)
- [Official SWE-bench Verified dataset revision](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified/tree/78f471bf655a3137b2e8a75af1501690ec009ec3). The bundled roster consists of all 500 `instance_id` values from the `default/test` split, sorted lexicographically and written one per line with LF endings. Prompts, patches and execution logs are not required.
