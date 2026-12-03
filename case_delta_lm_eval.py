"""Read one task's lm-evaluation-harness --log_samples JSONL files.

The harness writes one file per task, with doc_id, filter, doc_hash, and metric
values at the top level. Callers must supply files for the same task and dataset
configuration. This adapter requires doc_hash on every selected row; older logs
without hashes are deliberately unsupported. Prompts and responses are ignored.

Schema source: EleutherAI/lm-evaluation-harness, lm_eval/evaluator.py and
lm_eval/loggers/evaluation_tracker.py (save_results_samples).
"""

import json
from dataclasses import dataclass
from decimal import Decimal, DecimalException
from pathlib import Path


_MISSING = object()
_METADATA = {
    "doc_id", "doc", "filter", "metrics", "doc_hash", "prompt_hash",
    "target_hash", "target", "arguments", "resps", "filtered_resps",
}


@dataclass(frozen=True)
class _Sample:
    where: str
    score: object
    doc_hash: object
    metrics: object


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _constant(_: str) -> object:
    raise ValueError("non-finite JSON number")


def _read(path: Path, metric: str) -> dict[str, dict[str, _Sample]]:
    filters: dict[str, dict[str, _Sample]] = {}
    try:
        with path.open(encoding="utf-8-sig") as source:
            for line_no, line in enumerate(source, 1):
                if not line.strip():
                    continue
                where = f"{path}, line {line_no}"
                try:
                    row = json.loads(
                        line, object_pairs_hook=_object, parse_constant=_constant,
                        parse_float=Decimal,
                    )
                except (ValueError, DecimalException):
                    raise ValueError(f"{where}: invalid JSON") from None
                if not isinstance(row, dict):
                    raise ValueError(f"{where}: expected a JSON object")
                doc_id = row.get("doc_id")
                if type(doc_id) is not int or doc_id < 0:
                    raise ValueError(f"{where}: doc_id must be a non-negative integer")
                name = row.get("filter")
                if not isinstance(name, str) or not name.strip() or not name.isprintable():
                    raise ValueError(f"{where}: filter must be a nonblank printable string")
                cases = filters.setdefault(name, {})
                case_id = str(doc_id)
                if case_id in cases:
                    raise ValueError(f"{where}: duplicate doc_id {case_id} for a filter")
                cases[case_id] = _Sample(
                    where, row.get(metric, _MISSING), row.get("doc_hash", _MISSING),
                    row.get("metrics", _MISSING),
                )
    except UnicodeError:
        raise ValueError(f"{path}: invalid UTF-8") from None
    if not filters:
        raise ValueError(f"{path}: no samples")
    return filters


def _selected(cases: dict[str, _Sample]) -> dict[str, bool]:
    results = {}
    for case_id, sample in cases.items():
        score = sample.score
        if score is _MISSING:
            raise ValueError(f"{sample.where}: selected metric field is missing")
        if type(score) not in (bool, int, Decimal) or score not in (0, 1):
            raise ValueError(
                f"{sample.where}: selected metric must be a flat binary value "
                "(true, false, 0, or 1)"
            )
        if not isinstance(sample.doc_hash, str) or not sample.doc_hash.strip():
            raise ValueError(
                f"{sample.where}: doc_hash is required on every selected sample; "
                "unhashed legacy logs are unsupported"
            )
        results[case_id] = bool(score)
    return results


def read_lm_eval_pair(
    baseline: Path, candidate: Path, metric: str, filter_name: str | None = None,
    *, expected_hashes: dict[str, str] | None = None,
) -> tuple[dict[str, bool], dict[str, bool]]:
    """Read and align binary scores for one task, metric, and identical filter.

    Filter inference succeeds only when the union of both files' filter names
    contains exactly one name. An explicit filter must exist in both files.
    Repeated doc_id values are allowed across filters, never within a filter.
    Selected ID sets and their nonempty, opaque doc_hash strings must agree.
    Numeric JSON 0/1 and 0.0/1.0 are accepted alongside JSON booleans; no
    thresholding, nested metric lookup, or string coercion is performed.
    """
    if not isinstance(metric, str) or not metric.strip() or metric in _METADATA:
        raise ValueError("metric must name a per-sample score field")
    if filter_name is not None and (
        not isinstance(filter_name, str) or not filter_name.strip()
        or not filter_name.isprintable()
    ):
        raise ValueError("filter_name must be a nonblank printable string")
    before = _read(baseline, metric)
    after = _read(candidate, metric)
    if filter_name is None:
        names = before.keys() | after.keys()
        if len(names) != 1:
            raise ValueError(
                f"{baseline} and {candidate}: multiple or different filters; "
                "select a filter with --filter"
            )
        filter_name = next(iter(names))
    for path, filters in ((baseline, before), (candidate, after)):
        if filter_name not in filters:
            raise ValueError(f"{path}: selected filter is absent")
    left, right = before[filter_name], after[filter_name]
    for cases in (left, right):
        for sample in cases.values():
            if sample.metrics is not _MISSING and (
                not isinstance(sample.metrics, list)
                or not all(isinstance(name, str) for name in sample.metrics)
                or metric not in sample.metrics
            ):
                raise ValueError(f"{sample.where}: selected metric is not in metrics list")
    baseline_scores, candidate_scores = _selected(left), _selected(right)
    if left.keys() != right.keys():
        raise ValueError(
            f"{baseline} and {candidate}: selected doc_id sets differ "
            f"(baseline only: {len(left.keys() - right.keys())}; "
            f"candidate only: {len(right.keys() - left.keys())})"
        )
    for case_id, sample in left.items():
        other = right[case_id]
        if sample.doc_hash != other.doc_hash:
            raise ValueError(
                f"{other.where}: doc_hash differs for doc_id {case_id} "
                f"from {sample.where}"
            )
        if expected_hashes and case_id in expected_hashes and sample.doc_hash != expected_hashes[case_id]:
            raise ValueError(f"{other.where}: doc_hash for case {case_id} differs from the protection file")
    return baseline_scores, candidate_scores
