"""Reproduce the Qwen/OpenHands comparison from two pinned leaderboard submissions."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent
REVISION = "40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
ROOT_URL = f"https://raw.githubusercontent.com/SWE-bench/experiments/{REVISION}/evaluation/verified"
RUNS = (
    ("30B-A3B", "1730846aa8e8f1d91ed6274aee798a02d89ba12a9ef1a66555a3cf12a1a0eac2"),
    ("480B-A35B", "32e7e5b912600a6064b6c41bd07b81117e837ff7bf9db2fbf2f64e9dae83b32c"),
)
ROSTER_SHA = "a6b0fd7c8c2969a0eef892e032250adcfa6d32362d395c246930e61b575ac9b9"


def read_run(size, digest, roster):
    name = f"20250805_openhands-Qwen3-Coder-{size}-Instruct"
    with urlopen(f"{ROOT_URL}/{name}/results/results.json", timeout=35) as response:
        raw = response.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{size}: upstream result checksum mismatch")
    summary = json.loads(raw)
    groups = {}
    for field in ("resolved", "no_logs", "no_generation"):
        values = summary[field]
        ids = set(values)
        if not isinstance(values, list) or len(values) != len(ids) or not ids <= roster:
            raise ValueError(f"{size}: invalid IDs in {field}")
        groups[field] = ids
    missing = groups["no_logs"] | groups["no_generation"]
    if groups["resolved"] & missing:
        raise ValueError(f"{size}: resolved cases also marked missing")
    return groups["resolved"], missing


def issue_link(case_id):
    project, number = case_id.rsplit("-", 1)
    return f"[{case_id}](https://github.com/{project.replace('__', '/')}/issues/{number})"


def case_index(report, excluded):
    lines = [
        "# Which SWE-bench cases changed?", "",
        "OpenHands with Qwen3-Coder-30B-A3B-Instruct → Qwen3-Coder-480B-A35B-Instruct. "
        "Each link opens the original GitHub issue or pull request.", "",
        f"Compared **{report['cases']}** cases with records for both runs. "
        f"**{report['both_passed']}** were resolved by both and **{report['both_failed']}** "
        "were resolved by neither.", "",
        "Excluded for missing logs or generations in at least one run: "
        + (", ".join(map(issue_link, sorted(excluded))) or "none") + ".", "",
    ]
    for title, key in (("Resolved only by 30B", "regressed"), ("Resolved only by 480B", "fixed")):
        ids = report[key]
        lines.extend([f"## {title} ({len(ids)})", ""])
        lines.extend(f"- {issue_link(i)}" for i in ids)
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new or empty output directory")
    parser.add_argument("--cli", type=Path, default=HERE.parents[1] / "case_delta.py",
                        help="path to case_delta.py or a downloaded case-delta.pyz")
    args = parser.parse_args()
    roster_bytes = (HERE / "verified-ids.txt").read_bytes()
    if hashlib.sha256(roster_bytes).hexdigest() != ROSTER_SHA:
        parser.exit(2, "verified-ids.txt does not match the pinned dataset\n")
    roster = set(roster_bytes.decode("ascii").splitlines())
    if len(roster) != 500 or not all(re.fullmatch(r"[\w.-]+__[\w.-]+-\d+", i) for i in roster):
        parser.exit(2, "invalid SWE-bench Verified roster\n")
    runs = [read_run(size, digest, roster) for size, digest in RUNS]
    excluded = set.union(*(missing for _, missing in runs))
    included = sorted(roster - excluded)
    out = args.output
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error("choose a new or empty output directory")
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for (size, _), (resolved, _) in zip(RUNS, runs):
        path = out / f"Qwen3-Coder-{size}.jsonl"
        paths.append(path)
        rows = (json.dumps({"id": i, "passed": i in resolved}) for i in included)
        path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    cli = [sys.executable, str(args.cli.resolve()), *map(str, paths)]
    subprocess.run([*cli, "--format", "json", "-o", str(out / "comparison.json")], check=True)
    subprocess.run([*cli, "--format", "html", "-o", str(out / "comparison.html")], check=True)
    report = json.loads((out / "comparison.json").read_text(encoding="utf-8"))
    (out / "cases.md").write_text(case_index(report, excluded), encoding="utf-8", newline="\n")
    print(f"{report['cases']} matched, {len(excluded)} excluded, "
          f"{len(report['fixed'])} newly resolved, {len(report['regressed'])} newly unresolved")


if __name__ == "__main__":
    main()
