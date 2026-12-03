import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from case_delta import compare
from case_delta_data import load_demo
from case_delta_html import html_report
from scripts.build_release import build

ROOT = Path(__file__).resolve().parents[1]


class EmbeddedData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_payload = False
        self.chunks = []
        self.scripts = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.scripts += 1
            self.in_payload = dict(attrs).get("id") == "changes-data"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_payload = False

    def handle_data(self, data):
        if self.in_payload:
            self.chunks.append(data)


class ReportTests(unittest.TestCase):
    def run_cli(self, *args, entry=None):
        flags = ["-I"] if entry else []
        return subprocess.run(
            [sys.executable, *flags, str(entry or ROOT / "case_delta.py"), *map(str, args)],
            cwd=self.directory, capture_output=True, encoding="utf-8",
        )

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def test_offline_demo_matches_published_evaluation(self):
        before, after = load_demo()
        report = compare(before, after)
        self.assertEqual((report["cases"], report["baseline_passed"], report["candidate_passed"]),
                         (410, 145, 203))
        self.assertEqual((len(report["fixed"]), len(report["regressed"])), (92, 34))

    def test_html_embeds_ids_as_data_and_escapes_display_names(self):
        key = '文档 </script> & "quoted"'
        report = compare({key: True}, {key: False})
        document = html_report(report, "<baseline>", "candidate&2")
        parser = EmbeddedData()
        parser.feed(document)
        self.assertEqual(parser.scripts, 2)
        self.assertEqual(json.loads("".join(parser.chunks)), {"fixed": [], "regressed": [key]})
        self.assertIn("&lt;baseline&gt;", document)
        self.assertIn("candidate&amp;2", document)

    def test_output_file_and_regression_exit_code(self):
        path = self.directory / "my report.html"
        result = self.run_cli("--demo", "--format", "html", "--output", path, "--fail-on-regression")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("Aya Expanse 32B", path.read_text(encoding="utf-8"))

    def test_invalid_comparison_preserves_report_and_inputs(self):
        path = self.directory / "output.md"
        path.write_text("keep me", encoding="utf-8")
        result = self.run_cli("missing.jsonl", "missing.jsonl", "-o", path)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(path.read_text(encoding="utf-8"), "keep me")
        source = self.directory / "input"
        line = '{"id":"1","passed":true}'
        source.write_text(line, encoding="utf-8")
        self.assertEqual(self.run_cli(source, source, "-o", source).returncode, 2)
        self.assertEqual(source.read_text(encoding="utf-8"), line)

    def test_zipapp_is_self_contained_and_reproducible(self):
        first = self.directory / "case-delta.pyz"
        second = self.directory / "another.pyz"
        build(first)
        build(second)
        self.assertEqual(hashlib.sha256(first.read_bytes()).digest(), hashlib.sha256(second.read_bytes()).digest())
        report = self.run_cli("--demo", "--format", "json", entry=first)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(json.loads(report.stdout), compare(*load_demo()))
        html = self.run_cli("--demo", "--format", "html", entry=first)
        self.assertEqual(html.returncode, 0, html.stderr)
        self.assertIn("<!doctype html>", html.stdout)
