"""Run Case Delta for a composite action without logging report data."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


CLI = Path(__file__).resolve().parents[1] / "case_delta.py"


def error(message: str) -> None:
    """Keep diagnostic data inside one GitHub Actions error annotation."""
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::error::{escaped}", file=sys.stderr)


def main() -> int:
    if sys.version_info < (3, 10):
        error("Case Delta requires Python 3.10 or newer.")
        return 2

    try:
        workspace = Path(os.environ["GITHUB_WORKSPACE"])
        summary = Path(os.environ["GITHUB_STEP_SUMMARY"])
        paths = []
        for name in ("BASELINE", "CANDIDATE"):
            value = os.environ.get(f"CASE_DELTA_{name}", "")
            if not value.strip():
                raise ValueError(f"The {name.lower()} input is required.")
            path = Path(value)
            paths.append(str(path if path.is_absolute() else workspace / path))
        fail = os.environ.get("CASE_DELTA_FAIL_ON_REGRESSION", "false").strip().lower()
        if fail not in ("true", "false"):
            raise ValueError("fail-on-regression must be true or false.")
    except (KeyError, ValueError) as exc:
        error(str(exc))
        return 2

    args = [sys.executable, str(CLI), *paths, "--format", "markdown"]
    protect = os.environ.get("CASE_DELTA_PROTECT")
    if protect:
        args.append("--protect=" + str(workspace / protect))
    for name in ("metric", "filter"):
        value = os.environ.get(f"CASE_DELTA_{name.upper()}", "")
        if value:
            args.extend((f"--{name}", value))
    if fail == "true":
        args.append("--fail-on-regression")

    try:
        result = subprocess.run(
            args, capture_output=True, encoding="utf-8", check=False,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        if result.returncode in (0, 1):
            with summary.open("a", encoding="utf-8", newline="\n") as destination:
                destination.write("\n" + result.stdout)
                if not result.stdout.endswith("\n"):
                    destination.write("\n")
        else:
            error(result.stderr.strip() or f"Case Delta exited with status {result.returncode}.")
        return result.returncode
    except (OSError, UnicodeError) as exc:
        error(str(exc))
        return 2


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
