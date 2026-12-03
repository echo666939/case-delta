import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from scripts import action_summary


ROOT = Path(__file__).resolve().parents[1]


class ActionSummaryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.workspace = Path(self.directory.name) / "workspace with spaces"
        self.workspace.mkdir()
        self.baseline = self.workspace / "baseline $(echo unsafe) [one].jsonl"
        self.candidate = self.workspace / "candidate 测试.jsonl"
        self.summary = Path(self.directory.name) / "summary.md"
        self.summary.write_text("Earlier summary.\n", encoding="utf-8")
        self.write_run(self.baseline, True)
        self.write_run(self.candidate, False)
        self.env = {
            **os.environ,
            "GITHUB_WORKSPACE": str(self.workspace),
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "CASE_DELTA_BASELINE": self.baseline.name,
            "CASE_DELTA_CANDIDATE": self.candidate.name,
            "CASE_DELTA_METRIC": "",
            "CASE_DELTA_FILTER": "",
            "CASE_DELTA_FAIL_ON_REGRESSION": "false",
        }

    @staticmethod
    def write_run(path, passed):
        path.write_text(json.dumps({"id": "::error::题目 `one`", "passed": passed}),
                        encoding="utf-8")

    def run_action(self, **changes):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts/action_summary.py")],
            env={**self.env, **changes}, cwd=self.directory.name,
            capture_output=True, encoding="utf-8", check=False,
        )

    def call_main(self, run_result=None, **changes):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(action_summary.os, "environ", {**self.env, **changes}), \
                mock.patch.object(action_summary.subprocess, "run") as run, \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            run.return_value = run_result or subprocess.CompletedProcess([], 0, "# Report\n", "")
            status = action_summary.main()
        return status, run, stdout.getvalue(), stderr.getvalue()

    def test_default_reports_regression_without_failing_or_logging_report(self):
        result = self.run_action()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        summary = self.summary.read_text(encoding="utf-8")
        self.assertTrue(summary.startswith("Earlier summary.\n"))
        self.assertIn("# Benchmark comparison", summary)
        self.assertIn("## Regressed (1)", summary)
        self.assertIn("::error::题目 `one`", summary)

    def test_failing_gate_still_writes_report_and_returns_one(self):
        result = self.run_action(CASE_DELTA_FAIL_ON_REGRESSION="true")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("## Regressed (1)", self.summary.read_text(encoding="utf-8"))
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    def test_absolute_paths_and_non_regressing_gate(self):
        result = self.run_action(
            CASE_DELTA_BASELINE=str(self.baseline),
            CASE_DELTA_CANDIDATE=str(self.baseline),
            CASE_DELTA_FAIL_ON_REGRESSION="true",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("## Regressed (0)", self.summary.read_text(encoding="utf-8"))

    def test_input_error_leaves_summary_unchanged(self):
        self.candidate.write_text("invalid JSON", encoding="utf-8")
        result = self.run_action()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("invalid JSON", result.stderr)
        self.assertEqual(self.summary.read_text(encoding="utf-8"), "Earlier summary.\n")

    def test_workspace_relative_protection_path_through_real_cli(self):
        policy = self.workspace / "case selection.json"
        policy.write_text(json.dumps({"version": 1, "format": "native",
                                     "cases": {"::error::题目 `one`": None}}), encoding="utf-8")
        result = self.run_action(CASE_DELTA_PROTECT=policy.name)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("0 of 1 passed", self.summary.read_text(encoding="utf-8"))

    def test_metric_and_filter_are_passed_as_single_arguments(self):
        metric, filter_name = "exact match; $(echo unsafe)", "filter name `quoted`"
        status, run, stdout, stderr = self.call_main(
            CASE_DELTA_METRIC=metric, CASE_DELTA_FILTER=filter_name,
            CASE_DELTA_FAIL_ON_REGRESSION="true",
        )
        self.assertEqual(status, 0, stderr)
        self.assertEqual(run.call_args.args[0], [
            sys.executable, str(ROOT / "case_delta.py"),
            str(self.baseline), str(self.candidate), "--format", "markdown",
            "--metric", metric, "--filter", filter_name, "--fail-on-regression",
        ])
        self.assertNotIn("shell", run.call_args.kwargs)
        self.assertEqual(run.call_args.kwargs["env"]["PYTHONIOENCODING"], "utf-8")
        self.assertEqual(stdout, "")

    def test_lm_eval_selection_and_gate_through_real_cli(self):
        metric, selected = "exact match; $(echo unsafe)", "selected `filter`"
        for path, passed in ((self.baseline, True), (self.candidate, False)):
            rows = [
                {"doc_id": 9, "doc_hash": "document-nine", "filter": selected,
                 metric: passed, "doc": {"prompt": "private prompt"}},
                {"doc_id": 9, "doc_hash": "document-nine", "filter": "other",
                 metric: not passed},
            ]
            path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        for gate, expected in (("false", 0), ("true", 1)):
            with self.subTest(gate=gate):
                self.summary.write_text("Earlier summary.\n", encoding="utf-8")
                result = self.run_action(
                    CASE_DELTA_METRIC=metric, CASE_DELTA_FILTER=selected,
                    CASE_DELTA_FAIL_ON_REGRESSION=gate,
                )
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual((result.stdout, result.stderr), ("", ""))
                summary = self.summary.read_text(encoding="utf-8")
                self.assertIn("## Regressed (1)", summary)
                self.assertIn("## Fixed (0)", summary)
                self.assertIn(metric, summary)
                self.assertIn(selected, summary)
                self.assertNotIn("private prompt", summary)
        self.summary.write_text("Earlier summary.\n", encoding="utf-8")
        result = self.run_action(CASE_DELTA_METRIC=metric)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("::error::"))
        self.assertEqual(self.summary.read_text(encoding="utf-8"), "Earlier summary.\n")

    def test_error_annotation_cannot_inject_workflow_commands(self):
        result = subprocess.CompletedProcess(
            [], 2, "::warning::untrusted output", "bad 50%\r\n::error::injected\n",
        )
        status, _, stdout, stderr = self.call_main(result)
        self.assertEqual(status, 2)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "::error::bad 50%25%0D%0A::error::injected\n")
        self.assertEqual(self.summary.read_text(encoding="utf-8"), "Earlier summary.\n")

    def test_unexpected_exit_code_is_propagated(self):
        status, _, stdout, stderr = self.call_main(subprocess.CompletedProcess([], 17, "", ""))
        self.assertEqual(status, 17)
        self.assertEqual(stdout, "")
        self.assertIn("status 17", stderr)
        self.assertEqual(self.summary.read_text(encoding="utf-8"), "Earlier summary.\n")

    def test_invalid_inputs_do_not_start_cli(self):
        for changes in ({"CASE_DELTA_BASELINE": ""},
                        {"CASE_DELTA_CANDIDATE": " "},
                        {"CASE_DELTA_FAIL_ON_REGRESSION": "yes"}):
            with self.subTest(changes=changes):
                status, run, stdout, stderr = self.call_main(**changes)
                self.assertEqual(status, 2)
                run.assert_not_called()
                self.assertEqual(stdout, "")
                self.assertTrue(stderr.startswith("::error::"))

    def test_summary_write_error_returns_two(self):
        result = self.run_action(GITHUB_STEP_SUMMARY=str(self.workspace))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("::error::"))


if __name__ == "__main__":
    unittest.main()
