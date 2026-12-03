"""Compare two benchmark runs by case ID. Requires Python 3.10+."""

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import TypedDict

VERSION = "0.4.0"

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


def write_report(path: Path, content: str) -> None:
    """Replace a report only after its full UTF-8 contents have been written."""
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False,
        ) as file:
            temp_path = Path(file.name)
            file.write(content + "\n")
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", nargs="?", type=Path, help="original JSONL results")
    parser.add_argument("candidate", nargs="?", type=Path, help="new JSONL results")
    parser.add_argument("--demo", action="store_true", help="compare the bundled Aya evaluation runs")
    parser.add_argument("--version", action="version", version=f"Case Delta {VERSION}")
    parser.add_argument("--metric", help="read lm-eval --log_samples files with this binary metric")
    parser.add_argument("--filter", help="select one named lm-eval filter from both runs")
    parser.add_argument("--format", choices=("markdown", "json", "html"), default="markdown")
    parser.add_argument("-o", "--output", type=Path, help="write a UTF-8 report to this file")
    parser.add_argument("--limit", type=int, default=20, metavar="N",
                        help="maximum IDs per Markdown list (default: 20)")
    parser.add_argument("--fail-on-regression", action="store_true",
                        help="return status 1 if any previously passing case fails")
    parser.add_argument("--protect", type=Path, metavar="FILE",
                        help="require every selected case to pass in the candidate")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be zero or greater")
    if args.demo:
        if any(x is not None for x in (args.baseline, args.candidate, args.metric, args.filter)):
            parser.error("--demo cannot be combined with input paths, --metric or --filter")
    elif args.baseline is None or args.candidate is None:
        parser.error("provide both baseline and candidate paths, or use --demo")
    note = ""
    try:
        policy = None
        protection = None
        if args.protect:
            from case_delta_protection import check_candidate, read_protection
            if args.output and args.output.resolve() == args.protect.resolve():
                parser.error("--output must be different from the protection file")
            policy = read_protection(args.protect)
            if (policy["format"] == "aya-demo") != args.demo:
                parser.error("use an aya-demo protection file only with --demo")
            if policy["format"] == "lm-eval":
                for name in ("metric", "filter"):
                    supplied = getattr(args, name)
                    if supplied is not None and supplied != policy[name]:
                        parser.error(f"--{name} differs from the protection file")
                    setattr(args, name, policy[name])
            elif args.metric is not None or args.filter is not None:
                parser.error("lm-eval logs require an lm-eval protection file")
        if args.filter is not None and args.metric is None:
            parser.error("--filter requires --metric")
        if args.demo:
            from case_delta_data import CREDIT, load_demo
            baseline, candidate = load_demo()
            names = ("Aya Expanse 8B", "Aya Expanse 32B")
            note = CREDIT
        else:
            if args.output and any(args.output.resolve() == p.resolve() for p in (args.baseline, args.candidate)):
                parser.error("--output must be different from both input files")
            names = (args.baseline.name, args.candidate.name)
            if args.metric is not None:
                from case_delta_lm_eval import read_lm_eval_pair
                baseline, candidate = read_lm_eval_pair(
                    args.baseline, args.candidate, args.metric, args.filter,
                    expected_hashes=policy["cases"] if policy else None,
                )
                note = f"lm-eval metric {args.metric}"
                if args.filter is not None:
                    note += f" · filter {args.filter}"
            else:
                baseline, candidate = read_run(args.baseline), read_run(args.candidate)
        report = compare(baseline, candidate)
        if policy:
            protection = check_candidate(policy, candidate)
        if args.format == "html":
            from case_delta_html import html_report
            content = html_report(report, *names, note, protection=protection)
        elif args.format == "json":
            content = json.dumps({**report, "protection": protection} if protection else report, indent=2)
        else:
            content = markdown(report, args.limit)
            if protection:
                content += f"\n\n## Protected cases\n\n{protection['passed']} of {protection['total']} passed."
                for case_id in protection["failed"][:args.limit]:
                    content += "\n- Failed: " + code_span(case_id)
                if len(protection["failed"]) > args.limit:
                    content += "\n- More failed protected IDs are available in JSON."
            if note:
                content += "\n\n" + (note if args.demo else code_span(note))
        if args.output:
            write_report(args.output, content)
        else:
            print(content)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"case-delta: {exc}\n")
    return int(bool((args.fail_on_regression and report["regressed"]) or (protection and protection["failed"])))


if __name__ == "__main__":
    # Redirected reports should be UTF-8 on Windows as well as Unix.
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
