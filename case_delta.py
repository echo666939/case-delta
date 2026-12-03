"""Compare two JSONL benchmark runs by case ID. Requires Python 3.10+."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import TypedDict


class Report(TypedDict):
    cases: int
    baseline_passed: int
    candidate_passed: int
    both_passed: int
    both_failed: int
    delta_pp: float
    fixed: list[str]
    regressed: list[str]


def read_run(path: Path) -> dict[str, bool]:
    results = {}
    with path.open(encoding="utf-8-sig") as source:
        for line_no, line in enumerate(source, 1):
            if not line.strip():
                continue
            where = f"{path}, line {line_no}"
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{where}: invalid JSON ({exc.msg})") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{where}: expected a JSON object")
            case_id = row.get("id")
            if not isinstance(case_id, str) or not case_id.strip() or not case_id.isprintable():
                raise ValueError(f"{where}: id must be a nonblank, printable string")
            if not isinstance(row.get("passed"), bool):
                raise ValueError(f"{where}: passed must be true or false")
            if case_id in results:
                raise ValueError(f"{where}: duplicate id {case_id!r}")
            results[case_id] = row["passed"]
    if not results:
        raise ValueError(f"{path}: no cases")
    return results


def compare(baseline: dict[str, bool], candidate: dict[str, bool]) -> Report:
    if baseline.keys() != candidate.keys():
        details = []
        for label, ids in (("baseline only", baseline.keys() - candidate.keys()),
                           ("candidate only", candidate.keys() - baseline.keys())):
            if ids:
                sample = ", ".join(repr(i) for i in sorted(ids)[:5])
                details.append(f"{label} ({len(ids)}): {sample}")
        raise ValueError("case IDs differ. " + ". ".join(details))
    if not baseline:
        raise ValueError("cannot compare empty runs")

    fixed = sorted(i for i in baseline if not baseline[i] and candidate[i])
    regressed = sorted(i for i in baseline if baseline[i] and not candidate[i])
    before, after = sum(baseline.values()), sum(candidate.values())
    total = len(baseline)
    return Report(
        cases=total, baseline_passed=before, candidate_passed=after,
        both_passed=before - len(regressed), both_failed=total - before - len(fixed),
        delta_pp=round(100 * (after - before) / total, 6),
        fixed=fixed, regressed=regressed,
    )


def code_span(case_id: str) -> str:
    """Render any printable identifier as a literal Markdown code span."""
    runs = re.findall(r"`+", case_id)
    fence = "`" * (1 + max(map(len, runs), default=0))
    return f"{fence} {case_id} {fence}"


def markdown(report: Report, limit: int) -> str:
    total = report["cases"]
    lines = ["# Benchmark comparison", "", "| Run | Passed | Pass rate |",
             "| --- | ---: | ---: |"]
    for name, count in (("Baseline", report["baseline_passed"]),
                        ("Candidate", report["candidate_passed"])):
        lines.append(f"| {name} | {count}/{total} | {100 * count / total:.2f}% |")
    lines += ["", f"Pass rate change: {report['delta_pp']:+.2f} percentage points.",
              f"Passed both: {report['both_passed']}. Failed both: {report['both_failed']}."]
    for label, ids in (("Fixed", report["fixed"]), ("Regressed", report["regressed"])):
        lines += ["", f"## {label} ({len(ids)})", ""]
        if not ids:
            lines.append("None.")
        for case_id in ids[:limit]:
            lines.append(f"- {code_span(case_id)}")
        if len(ids) > limit:
            lines.append(f"- {len(ids) - limit} more (use JSON for the full list).")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="original JSONL results")
    parser.add_argument("candidate", type=Path, help="new JSONL results")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--limit", type=int, default=20, metavar="N",
                        help="maximum IDs per Markdown list (default: 20)")
    parser.add_argument("--fail-on-regression", action="store_true",
                        help="return status 1 if any previously passing case fails")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be zero or greater")
    try:
        report = compare(read_run(args.baseline), read_run(args.candidate))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"case-delta: {exc}\n")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(markdown(report, args.limit))
    return int(args.fail_on_regression and bool(report["regressed"]))


if __name__ == "__main__":
    # Redirected reports should be UTF-8 on Windows as well as Unix.
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
