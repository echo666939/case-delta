"""Prepare matching question lists for an AggieFlow single-pass rerun."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from prepare import read_release, write_scores


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip())
    return result.stdout


def questions_at(repo, revision):
    questions = {}
    files = git(repo, "ls-tree", "-z", "--name-only", revision + ":eval/questions")
    for name in files.decode("utf-8").split("\0"):
        if not name.endswith(".jsonl"):
            continue
        data = git(repo, "show", f"{revision}:eval/questions/{name}")
        for line in data.splitlines():
            if not line.strip():
                continue
            question = json.loads(line)
            key = question["id"]
            if not isinstance(key, str) or not key or not key.isprintable():
                raise ValueError(f"{name}: invalid question ID")
            if key.strip() != key or "#" in key:
                raise ValueError(f"{name}: ID cannot be represented in an upstream --ids list")
            if key in questions:
                raise ValueError(f"{name}: duplicate question ID {key}")
            # The upstream scorer uses the file name to infer default tools.
            questions[key] = (name, question)
    if not questions:
        raise ValueError(f"no question definitions at {revision}")
    return questions


def logged_revision(repo, commit):
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
        raise ValueError("expected a Git commit ID in the release shards")
    return git(repo, "rev-parse", "--verify", commit + "^{commit}").decode().strip()


def make_plan(repo, output, baseline_prefix, candidate_prefix):
    if output.exists():
        raise ValueError(f"choose a new output directory: {output}")
    results = repo / "eval/results"
    shards, (logged_commit, model, mode) = read_release(results, baseline_prefix)
    candidate_scores = None
    if candidate_prefix:
        candidate_shards, (commit, other_model, other_mode) = read_release(results, candidate_prefix)
        if (model, mode) != (other_model, other_mode):
            raise ValueError("model or retrieval mode differs between recorded runs")
        candidate = logged_revision(repo, commit)
        candidate_scores = {key: passed for shard in candidate_shards for key, passed in shard.items()}
    else:
        candidate = git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        if git(repo, "status", "--porcelain", "--untracked-files=all", "--", "eval/questions"):
            raise ValueError("question definitions differ from the candidate commit")
    baseline = logged_revision(repo, logged_commit)
    old = questions_at(repo, baseline)
    new = questions_at(repo, candidate)
    scores = {key: passed for shard in shards for key, passed in shard.items()}
    eligible = {key for key, (_, row) in new.items() if "known-gap" not in row.get("tags", [])}
    missing = scores.keys() - (old.keys() & eligible)
    if missing:
        raise ValueError("historical IDs absent or no longer eligible: " + ", ".join(sorted(missing)))
    if candidate_scores is not None:
        missing_scores = scores.keys() - candidate_scores.keys()
        if missing_scores:
            raise ValueError("candidate is missing historical scores: " + ", ".join(sorted(missing_scores)))
        unexpected = candidate_scores.keys() - eligible
        if unexpected:
            raise ValueError("candidate scored absent or ineligible IDs: " + ", ".join(sorted(unexpected)))
    changed = {key for key in scores if old[key] != new[key]}
    paired = scores.keys() - changed
    if not paired:
        raise ValueError("no historical questions still have the same definition")
    extra = eligible - scores.keys()
    lists = {f"paired-part{i}.txt": paired.intersection(shard) for i, shard in enumerate(shards, 1)}
    lists.update({"changed.txt": changed, "without-baseline.txt": extra})
    with TemporaryDirectory(dir=output.parent) as staging:
        plan = Path(staging) / "plan"
        plan.mkdir()
        for name, keys in lists.items():
            (plan / name).write_text("".join(key + "\n" for key in sorted(keys)), encoding="utf-8", newline="\n")
        write_scores({key: scores[key] for key in paired}, plan / "paired-baseline.jsonl")
        if candidate_scores is not None:
            write_scores({key: candidate_scores[key] for key in paired}, plan / "paired-candidate.jsonl")
        if output.exists():
            raise ValueError(f"choose a new output directory: {output}")
        plan.rename(output)
    print(f"{baseline} -> {candidate}; historical model {model}, mode {mode}")
    print(f"{len(paired)} comparable, {len(changed)} changed, {len(extra)} without a baseline score, "
          f"{len(new) - len(eligible)} tagged known-gap")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="AggieFlow checkout with the logged baseline in its Git history")
    parser.add_argument("output", type=Path, help="new directory for the baseline and --ids lists")
    parser.add_argument("--baseline", default="release-final", help="baseline shard prefix (default: release-final)")
    parser.add_argument("--candidate-results", help="compare recorded candidate shards at their logged commit")
    args = parser.parse_args()
    try:
        make_plan(args.repo, args.output, args.baseline, args.candidate_results)
    except (KeyError, OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
