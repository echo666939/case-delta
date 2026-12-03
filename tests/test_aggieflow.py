import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "aggieflow" / "plan_rerun.py"


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class AggieFlowTests(unittest.TestCase):
    def test_rerun_uses_logged_question_versions_and_rejects_missing_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "upstream"
            repo.mkdir()
            questions = repo / "eval/questions"
            results = repo / "eval/results"
            questions.mkdir(parents=True)
            results.mkdir()

            def git(*args):
                return subprocess.check_output([
                    "git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=unused-hooks",
                    "-C", str(repo), *args,
                ], text=True).strip()

            def commit(rows):
                write_jsonl(questions / "suite.jsonl", rows)
                git("add", "eval/questions")
                git("commit", "-qm", "Update questions")
                return git("rev-parse", "HEAD")

            def run(output, *args):
                return subprocess.run([sys.executable, "-B", str(EXAMPLE), str(repo), str(output), *args],
                                      capture_output=True, text=True)

            git("init", "-q")
            first = [{"id": "steady"}, {"id": "edited", "answer": "old"}]
            old = commit(first)
            second = [first[0], {"id": "edited", "answer": "new"}, {"id": "added"},
                      {"id": "skipped", "tags": ["known-gap"]}]
            new = commit(second)
            base = [{"id": q["id"], "passed": False, "commit": old, "model": "m", "mode": "hybrid"}
                    for q in first]
            write_jsonl(results / "release-final-part1.jsonl", base)
            plan = root / "plan"
            process = run(plan)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual((plan / "paired-part1.txt").read_text(), "steady\n")
            self.assertEqual((plan / "changed.txt").read_text(), "edited\n")
            self.assertEqual((plan / "without-baseline.txt").read_text(), "added\n")
            self.assertEqual(json.loads((plan / "paired-baseline.jsonl").read_text()), {"id": "steady", "passed": False})

            # Later edits to HEAD must never change what the two earlier score files meant.
            commit([{"id": "unrelated"}])
            recorded = [dict(row, commit=new, passed=True) for row in base]
            path = results / "next-part1.jsonl"
            write_jsonl(path, recorded)
            review = root / "review"
            process = run(review, "--candidate-results", "next")
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(json.loads((review / "paired-candidate.jsonl").read_text()), {"id": "steady", "passed": True})
            write_jsonl(path, recorded[:1])
            process = run(root / "invalid", "--candidate-results", "next")
            self.assertNotEqual(process.returncode, 0)
            self.assertIn("missing historical scores: edited", process.stderr)
            self.assertFalse((root / "invalid").exists())
