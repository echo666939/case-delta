"""Redistributable case IDs and binary scores for the built-in comparison."""

import csv
from importlib.resources import files


CREDIT = (
    "MMLU-ProX · English computer science · exact_match · custom-extract. "
    "Adapted from gililior/mmlu-prox-eval-predictions under CC BY 4.0 "
    "(https://creativecommons.org/licenses/by/4.0/). Source: "
    "https://huggingface.co/datasets/gililior/mmlu-prox-eval-predictions/tree/"
    "7ed529332cc75dfa3700ee35cbfb802d54f779a3"
)


def load_demo() -> tuple[dict[str, bool], dict[str, bool]]:
    before, after = {}, {}
    with files(__package__).joinpath("paired.csv").open(encoding="utf-8", newline="") as data:
        for row in csv.DictReader(data):
            before[row["doc_id"]] = row["aya_8b"] == "1"
            after[row["doc_id"]] = row["aya_32b"] == "1"
    return before, after
