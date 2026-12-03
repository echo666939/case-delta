"""Versioned lists of cases that must pass in each new candidate."""

import json
from pathlib import Path


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key in protection file")
        result[key] = value
    return result


def read_protection(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as source:
        policy = json.load(source, object_pairs_hook=_unique)
    if not isinstance(policy, dict) or type(policy.get("version")) is not int or policy["version"] != 1:
        raise ValueError("expected a version 1 protection file")
    kind = policy.get("format")
    if kind not in ("native", "lm-eval", "aya-demo"):
        raise ValueError("unknown protection file format")
    keys = {"version", "format", "cases"}
    if kind == "lm-eval":
        keys.update(("metric", "filter"))
        for name in ("metric", "filter"):
            value = policy.get(name)
            if not isinstance(value, str) or not value.strip() or not value.isprintable():
                raise ValueError(f"protection file needs a printable {name}")
    if set(policy) != keys:
        raise ValueError("unexpected or missing protection file fields")
    cases = policy["cases"]
    if not isinstance(cases, dict) or not cases:
        raise ValueError("protection file must contain at least one case")
    for case_id, digest in cases.items():
        if not case_id.strip() or not case_id.isprintable():
            raise ValueError("invalid protected case ID")
        if kind == "lm-eval":
            if not isinstance(digest, str) or not digest.strip():
                raise ValueError("each protected lm-eval case requires its doc_hash")
        elif digest is not None:
            raise ValueError("use null for a protected native or demo case")
    return policy


def check_candidate(policy: dict, candidate: dict[str, bool]) -> dict:
    cases = policy["cases"]
    missing = sorted(cases.keys() - candidate.keys())
    if missing:
        raise ValueError(f"{len(missing)} protected case(s) absent, including {missing[0]!r}")
    failing = sorted(case_id for case_id in cases if not candidate[case_id])
    return {"total": len(cases), "passed": len(cases) - len(failing), "failed": failing}
