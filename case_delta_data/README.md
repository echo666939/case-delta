# Built-in evaluation data

`paired.csv` is an adaptation of evaluation logs published by **gililior**, distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It contains the case ID and two binary scores. The Case Delta software is MIT-licensed. [Publisher's dataset card at the pinned revision](https://huggingface.co/datasets/gililior/mmlu-prox-eval-predictions/blob/7ed529332cc75dfa3700ee35cbfb802d54f779a3/README.md)

The task is the English computer science test split of MMLU-ProX. The two published runs evaluated Aya Expanse 8B and 32B with lm-evaluation-harness 0.4.11. For each run we selected the `exact_match` metric and `custom-extract` filter, matched all 410 document IDs and hashes, then retained the ID and the two scores. [Benchmark dataset](https://huggingface.co/datasets/li-lab/MMLU-ProX)

| Input log | SHA-256 |
| --- | --- |
| [Aya Expanse 8B](https://huggingface.co/datasets/gililior/mmlu-prox-eval-predictions/resolve/7ed529332cc75dfa3700ee35cbfb802d54f779a3/mmlu_prox_en/CohereLabs__aya-expanse-8b/samples_mmlu_prox_en_computer_science_2026-03-13T03-37-33.817829.jsonl) | `434dfd3f5cb535c49a08bbc6c537f8fa5951c0ed1b9942b60c1cc2ba8e496379` |
| [Aya Expanse 32B](https://huggingface.co/datasets/gililior/mmlu-prox-eval-predictions/resolve/7ed529332cc75dfa3700ee35cbfb802d54f779a3/mmlu_prox_en/CohereLabs__aya-expanse-32b/samples_mmlu_prox_en_computer_science_2026-03-25T09-45-31.898612.jsonl) | `0d66e9fd7703b23678079fce70ec85d41b963b37e93697169f8731b68ce19434` |

To reproduce, download the two logs as `aya-8b.jsonl` and `aya-32b.jsonl`, then run:

```sh
python case_delta.py aya-8b.jsonl aya-32b.jsonl --metric exact_match --filter custom-extract --format json
```

The results should match `python case_delta.py --demo --format json`. The four paired outcomes are 111 both correct, 173 both incorrect, 92 fixed and 34 regressed. The figures describe these particular runs. Their saved task configurations differ in several fields, and the publisher did not pin the model revisions.
