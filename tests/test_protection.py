import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from case_delta_protection import read_protection

ROOT = Path(__file__).resolve().parents[1]


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.policy = self.dir / "my protected.json"
        self.baseline = self.dir / "baseline.jsonl"
        self.candidate = self.dir / "candidate.jsonl"

    def save(self, policy):
        self.policy.write_text(json.dumps(policy), encoding="utf-8")

    def invoke(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "case_delta.py"),
                               "--protect", str(self.policy), *map(str, args)],
                              capture_output=True, encoding="utf-8")

    def test_native_gate_and_persistent_failure(self):
        self.save({"version": 1, "format": "native", "cases": {"csv/quoted-comma": None}})
        a, b = ROOT / "examples/baseline.jsonl", ROOT / "examples/candidate.jsonl"
        result = self.invoke(a, b, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["protection"], {"total": 1, "passed": 1, "failed": []})
        self.assertEqual(self.invoke(a, b, "--fail-on-regression").returncode, 1)
        for first in (a, b):
            failed = self.invoke(first, a, "--format", "html")
            self.assertEqual(failed.returncode, 1)
            self.assertIn("<code>csv/quoted-comma</code>", failed.stdout)

    def test_absent_and_invalid_selections_preserve_files(self):
        self.save({"version": 1, "format": "native", "cases": {"absent": None}})
        a = ROOT / "examples/baseline.jsonl"
        out = self.dir / "report.json"
        out.write_text("keep")
        self.assertEqual(self.invoke(a, a, "-o", out).returncode, 2)
        self.assertEqual(out.read_text(), "keep")
        previous = self.policy.read_bytes()
        self.assertEqual(self.invoke(a, a, "-o", self.policy).returncode, 2)
        self.assertEqual(self.policy.read_bytes(), previous)
        for contents in ('{"version":true,"format":"native","cases":{"a":null}}',
                         '{"version":1,"format":"native","cases":{}}',
                         '{"version":1,"format":"native","cases":{"a":null,"a":null}}',
                         '{"version":1,"format":"lm-eval","metric":"acc","filter":"f","cases":{"0":null}}'):
            self.policy.write_text(contents)
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                read_protection(self.policy)

    def test_lm_policy_binds_id_to_original_hash_filter_and_metric(self):
        self.save({"version": 1, "format": "lm-eval", "metric": "acc", "filter": "f",
                   "cases": {"0": "original"}})
        for path in (self.baseline, self.candidate):
            path.write_text(json.dumps({"doc_id": 0, "doc_hash": "original", "filter": "f", "acc": True}))
        pair = (self.baseline, self.candidate)
        self.assertEqual(self.invoke(*pair).returncode, 0)
        self.assertEqual(self.invoke(*pair, "--metric", "acc_norm").returncode, 2)
        self.assertEqual(self.invoke(*pair, "--filter", "other").returncode, 2)
        for path in pair:
            path.write_text(path.read_text().replace("original", "changed"))
        mismatch = self.invoke(*pair)
        self.assertEqual(mismatch.returncode, 2)
        self.assertIn("differs from the protection file", mismatch.stderr)

    def test_demo_policy_cannot_check_unrelated_native_numeric_ids(self):
        self.save({"version": 1, "format": "aya-demo", "cases": {"0": None}})
        self.assertEqual(self.invoke("--demo").returncode, 0)
        self.assertEqual(self.invoke(ROOT / "examples/baseline.jsonl", ROOT / "examples/candidate.jsonl").returncode, 2)
