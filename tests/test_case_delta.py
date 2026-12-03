import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from case_delta import code_span, compare, read_run


ROOT = Path(__file__).resolve().parents[1]


class CommandTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "case_delta.py"), *map(str, args)],
            capture_output=True, encoding="utf-8", check=False,
        )

    def test_example_shows_changes_hidden_by_equal_totals(self):
        baseline = ROOT / "examples/baseline.jsonl"
        candidate = ROOT / "examples/candidate.jsonl"
        result = self.run_cli(baseline, candidate, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "cases": 4, "baseline_passed": 2, "candidate_passed": 2,
            "both_passed": 1, "both_failed": 1, "delta_pp": 0,
            "fixed": ["csv/quoted-comma"], "regressed": ["csv/escaped-quote"],
        })
        result = self.run_cli(baseline, candidate, "--fail-on-regression")
        self.assertEqual(result.returncode, 1)
        self.assertIn("## Fixed (1)", result.stdout)
        self.assertIn("csv/escaped-quote", result.stdout)
        self.assertEqual(self.run_cli(baseline, baseline, "--fail-on-regression").returncode, 0)

    def test_mismatch_returns_only_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp, "baseline.jsonl")
            new = Path(tmp, "candidate.jsonl")
            base.write_text('{"id":"old","passed":true}', encoding="utf-8")
            new.write_text('{"id":"new","passed":true}', encoding="utf-8")
            result = self.run_cli(base, new, "--format", "json", "--fail-on-regression")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("baseline only (1): 'old'", result.stderr)
            self.assertIn("candidate only (1): 'new'", result.stderr)

    def test_limit_applies_only_to_markdown(self):
        paths = [ROOT / "examples/baseline.jsonl", ROOT / "examples/candidate.jsonl"]
        result = self.run_cli(*paths, "--limit", "0")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("csv/", result.stdout)
        self.assertIn("## Regressed (1)", result.stdout)
        self.assertIn("1 more", result.stdout)
        result = self.run_cli(*paths, "--format", "json", "--limit", "0")
        self.assertEqual(json.loads(result.stdout)["fixed"], ["csv/quoted-comma"])
        self.assertEqual(self.run_cli(*paths, "--limit", "-1").returncode, 2)

    def test_missing_file_reports_input_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp, "missing.jsonl")
            result = self.run_cli(missing, missing)
            self.assertEqual(result.returncode, 2)
            self.assertIn("missing.jsonl", result.stderr)
            self.assertEqual(result.stdout, "")


class InputTests(unittest.TestCase):
    def test_utf8_bom_crlf_blank_lines_and_extra_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "run.jsonl")
            path.write_bytes('\r\n{"id":"题 1","passed":true,"time":12}\r\n'.encode("utf-8-sig"))
            self.assertEqual(read_run(path), {"题 1": True})

    def test_invalid_records_identify_the_file_and_line(self):
        cases = [
            ('{"id":"x","passed":true}', "duplicate id"),
            ("[1]", "JSON object"), ("{", "invalid JSON"),
            ('{"id":"x2"}', "passed"), ('{"passed":false}', "id"),
            ('{"id":"  ","passed":false}', "id"),
            ('{"id":42,"passed":false}', "id"),
            ('{"id":"y","passed":1}', "passed"),
            ('{"id":"y","passed":"false"}', "passed"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "bad.jsonl")
            for row, expected in cases:
                with self.subTest(row=row):
                    path.write_text('{"id":"x","passed":true}\n\n' + row, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "bad.jsonl, line 3: .*" + expected):
                        read_run(path)

    def test_whitespace_only_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "empty.jsonl")
            path.write_text(" \n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no cases"):
                read_run(path)


class ComparisonTests(unittest.TestCase):
    def test_every_pair_of_four_case_runs(self):
        ids = ["a", "b", "c", "d"]
        runs = list(itertools.product((False, True), repeat=len(ids)))
        for before, after in itertools.product(runs, repeat=2):
            baseline = dict(zip(ids, before))
            candidate = dict(reversed(list(zip(ids, after))))
            report = compare(baseline, candidate)
            old_pass = {key for key in ids if baseline[key]}
            new_pass = {key for key in ids if candidate[key]}
            self.assertEqual(report["fixed"], sorted(new_pass - old_pass))
            self.assertEqual(report["regressed"], sorted(old_pass - new_pass))
            self.assertEqual(report["both_passed"], len(old_pass & new_pass))
            self.assertEqual(report["both_failed"], len(set(ids) - (old_pass | new_pass)))
            self.assertEqual(report["delta_pp"], 25 * (len(new_pass) - len(old_pass)))

    def test_markdown_quotes_markup_and_backticks_as_literal_text(self):
        self.assertEqual(code_span("case[2]"), "` case[2] `")
        self.assertEqual(code_span("a``b"), "``` a``b ```")
        self.assertEqual(code_span(" padded "), "`  padded  `")


if __name__ == "__main__":
    unittest.main()
