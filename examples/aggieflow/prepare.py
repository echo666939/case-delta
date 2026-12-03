"""Convert one single-pass AggieFlow release to Case Delta JSONL."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing the release shards")
    parser.add_argument("prefix", help="filename prefix before -partN.jsonl, such as release-final")
    parser.add_argument("output", type=Path, help="new output JSONL file")
    args = parser.parse_args()
    if not args.prefix or Path(args.prefix).name != args.prefix:
        parser.error("supply a filename prefix")
    start = args.prefix + "-part"
    parts = {}
    for path in args.directory.iterdir():
        if path.suffix != ".jsonl" or not path.stem.startswith(start):
            continue
        suffix = path.stem[len(start):]
        if not suffix.isascii() or not suffix.isdigit() or str(int(suffix)) != suffix:
            parser.error(f"invalid shard number in {path.name}")
        parts[int(suffix)] = path
    if not parts or sorted(parts) != list(range(1, len(parts) + 1)):
        parser.error("expected consecutive numbered shards starting at part1")
    settings = set()
    scores = {}
    for part in sorted(parts):
        path = parts[part]
        with path.open(encoding="utf-8-sig") as source:
            for n, line in enumerate(source, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                key, passed = row["id"], row["passed"]
                if not isinstance(key, str) or not key.strip() or not key.isprintable():
                    parser.error(f"{path.name}, line {n}: invalid ID")
                if key in scores:
                    parser.error(f"{path.name}, line {n}: repeated ID; use a single-pass run")
                if type(passed) not in (int, bool) or passed not in (0, 1):
                    parser.error(f"{path.name}, line {n}: expected a binary pass flag")
                settings.add((row["commit"], row["model"], row["mode"]))
                scores[key] = bool(passed)
    if len(settings) != 1 or not scores:
        parser.error("expected one nonempty run with consistent commit, model and mode")
    with args.output.open("x", encoding="utf-8", newline="\n") as destination:
        for key in sorted(scores):
            destination.write(json.dumps({"id": key, "passed": scores[key]}) + "\n")
    commit, model, mode = settings.pop()
    print(f"{len(scores)} cases from {len(parts)} shards; commit {commit}, model {model}, mode {mode}")


if __name__ == "__main__":
    main()
