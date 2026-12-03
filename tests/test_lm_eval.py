import json
import tempfile
import unittest
from pathlib import Path

from case_delta_lm_eval import read_lm_eval_pair


def sample(doc_id=0, score=True, filter_name="none", **fields):
    return {
        "doc_id": doc_id, "filter": filter_name, "doc_hash": f"document-{doc_id}",
        "acc": score, **fields,
    }


class LMEvalTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.baseline = Path(self.directory.name, "baseline.jsonl")
        self.candidate = Path(self.directory.name, "candidate.jsonl")

    def write(self, path, rows):
        path.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
            encoding="utf-8",
        )

    def pair(self, before, after=None, **kwargs):
        self.write(self.baseline, before)
        self.write(self.candidate, before if after is None else after)
        return read_lm_eval_pair(self.baseline, self.candidate, "acc", **kwargs)

    def test_aligns_by_doc_id_without_using_order_or_response(self):
        before = [sample(9, False), sample(2, True)]
        after = [sample(2, False), sample(9, True)]
        before[0].update(doc={"question": "private prompt"}, resps=[["old response"]])
        after[1].update(doc={"question": "ignored; identity comes from hash"})
        self.assertEqual(self.pair(before, after), (
            {"9": False, "2": True}, {"2": False, "9": True},
        ))

    def test_accepts_only_real_binary_json_types(self):
        scores = [True, False, 0, 1, 0.0, 1.0, -0.0]
        rows = [sample(i, value) for i, value in enumerate(scores)]
        expected = {str(i): bool(value) for i, value in enumerate(scores)}
        self.assertEqual(self.pair(rows), (expected, expected))
        for value in [0.5, -1, 2, "0", "true", None, [], {"acc": 1}]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "binary"):
                self.pair([sample(score=value)])

    def test_requires_flat_metric_and_does_not_guess_nested_scores(self):
        row = sample()
        del row["acc"]
        row["metrics"] = {"acc": True}
        with self.assertRaises(ValueError):
            self.pair([row])
        row.pop("metrics")
        with self.assertRaisesRegex(ValueError, "metric field is missing"):
            self.pair([row])

    def test_continuous_numbers_cannot_round_or_underflow_to_binary(self):
        self.write(self.candidate, [sample()])
        template = '{"doc_id":0,"filter":"none","doc_hash":"document-0","acc":%s}'
        for number in ["0.9999999999999999999999999", "1.00000000000000000000001",
                       "1e-9999", "1e9999"]:
            with self.subTest(number=number), self.assertRaisesRegex(ValueError, "binary"):
                self.baseline.write_text(template % number, encoding="utf-8")
                read_lm_eval_pair(self.baseline, self.candidate, "acc")

    def test_harness_metric_name_list_is_supported_and_checked(self):
        self.assertEqual(self.pair([sample(metrics=["acc", "acc_norm"])]), (
            {"0": True}, {"0": True},
        ))
        for names in [[], ["other"], ["acc", 1], "acc", None, {"acc": True}]:
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "metrics list"):
                self.pair([sample(metrics=names)])

    def test_doc_id_must_be_a_nonnegative_integer(self):
        for value in [True, False, -1, "0", 0.0, None, [], {}]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "doc_id"):
                self.pair([sample(doc_id=value)])
        row = sample()
        del row["doc_id"]
        with self.assertRaisesRegex(ValueError, "doc_id"):
            self.pair([row])

    def test_duplicate_ids_are_rejected_with_file_and_line(self):
        self.write(self.baseline, [sample(), sample()])
        self.write(self.candidate, [sample()])
        with self.assertRaisesRegex(ValueError, "line 2: duplicate doc_id 0") as caught:
            read_lm_eval_pair(self.baseline, self.candidate, "acc")
        self.assertIn(str(self.baseline), str(caught.exception))

    def test_multiple_filters_need_an_explicit_selection(self):
        rows = [sample(filter_name="strict"), sample(score=False, filter_name="lenient")]
        with self.assertRaisesRegex(ValueError, "select a filter with --filter"):
            self.pair(rows)
        self.assertEqual(self.pair(rows, filter_name="lenient"), (
            {"0": False}, {"0": False},
        ))

    def test_different_single_filters_across_runs_are_not_compared(self):
        before, after = [sample(filter_name="strict")], [sample(filter_name="lenient")]
        with self.assertRaisesRegex(ValueError, "different filters"):
            self.pair(before, after)
        with self.assertRaisesRegex(ValueError, "candidate.jsonl: selected filter is absent"):
            self.pair(before, after, filter_name="strict")

    def test_union_of_filters_is_ambiguous_even_if_one_is_common(self):
        before = [sample()]
        after = [sample(), sample(filter_name="strict")]
        with self.assertRaisesRegex(ValueError, "select a filter with --filter"):
            self.pair(before, after)
        self.assertEqual(self.pair(before, after, filter_name="none"), (
            {"0": True}, {"0": True},
        ))

    def test_explicit_selection_skips_other_filters_scores_and_hashes(self):
        unrelated = sample(filter_name="other", score=0.25)
        del unrelated["doc_hash"]
        self.assertEqual(self.pair([unrelated, sample()], filter_name="none"), (
            {"0": True}, {"0": True},
        ))

    def test_duplicate_ids_within_an_unselected_filter_are_still_rejected(self):
        rows = [sample(), sample(filter_name="other"), sample(filter_name="other")]
        with self.assertRaisesRegex(ValueError, "duplicate doc_id"):
            self.pair(rows, filter_name="none")

    def test_missing_or_invalid_filter_is_not_silently_selected(self):
        for value in [None, 0, "", " ", "bad\nfilter"]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "filter"):
                self.pair([sample(filter_name=value)])
        row = sample()
        del row["filter"]
        with self.assertRaisesRegex(ValueError, "filter"):
            self.pair([row])
        with self.assertRaisesRegex(ValueError, "selected filter is absent"):
            self.pair([sample()], filter_name="absent")

    def test_doc_hash_drift_is_rejected_without_echoing_hashes_or_prompts(self):
        secret = "PRIVATE PROMPT OR RESPONSE"
        before = sample(doc_hash="original")
        after = sample(doc_hash=secret, doc={"prompt": secret}, resps=[[secret]])
        with self.assertRaisesRegex(ValueError, "doc_hash differs for doc_id 0") as caught:
            self.pair([before], [after])
        message = str(caught.exception)
        self.assertIn("baseline.jsonl, line 1", message)
        self.assertIn("candidate.jsonl, line 1", message)
        self.assertNotIn(secret, message)

    def test_requires_hash_on_both_sides_and_rejects_unhashed_legacy_logs(self):
        unhashed = sample(doc={"question": "same doc is not an identity fallback"})
        del unhashed["doc_hash"]
        for before, after in [([unhashed], [sample()]), ([sample()], [unhashed]),
                              ([unhashed], [unhashed])]:
            with self.subTest(before=before, after=after):
                with self.assertRaisesRegex(ValueError, "doc_hash is required"):
                    self.pair(before, after)
        for value in [None, True, 1, "", " "]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "doc_hash"):
                self.pair([sample(doc_hash=value)])

    def test_different_selected_id_sets_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "doc_id sets differ") as caught:
            self.pair([sample(0)], [sample(1)])
        self.assertIn("baseline only: 1; candidate only: 1", str(caught.exception))

    def test_bom_crlf_blank_lines_and_large_ids(self):
        doc_id = 10 ** 40
        contents = "\r\n" + json.dumps(sample(doc_id)) + "\r\n\r\n"
        self.baseline.write_bytes(contents.encode("utf-8-sig"))
        self.candidate.write_text(contents, encoding="utf-8")
        self.assertEqual(read_lm_eval_pair(self.baseline, self.candidate, "acc"), (
            {str(doc_id): True}, {str(doc_id): True},
        ))

    def test_malformed_json_reports_location_without_source_content(self):
        secret = "PRIVATE PROMPT OR RESPONSE"
        cases = ["{", "[]", "null", '{"doc_id":0,"doc_id":1}',
                 '{"doc_id":NaN}', '{"doc_id":Infinity}',
                 '{"resps":"' + secret + '" broken}']
        self.write(self.candidate, [sample()])
        for bad in cases:
            with self.subTest(bad=bad):
                self.baseline.write_text("\n" + bad, encoding="utf-8")
                with self.assertRaises(ValueError) as caught:
                    read_lm_eval_pair(self.baseline, self.candidate, "acc")
                message = str(caught.exception)
                self.assertIn("baseline.jsonl, line 2", message)
                self.assertNotIn(secret, message)

    def test_empty_files_invalid_utf8_and_missing_files(self):
        self.write(self.candidate, [sample()])
        for text in ["", "\n \n"]:
            self.baseline.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no samples"):
                read_lm_eval_pair(self.baseline, self.candidate, "acc")
        self.baseline.write_bytes(b"\xffprivate data")
        with self.assertRaisesRegex(ValueError, "invalid UTF-8"):
            read_lm_eval_pair(self.baseline, self.candidate, "acc")
        self.baseline.unlink()
        with self.assertRaises(FileNotFoundError):
            read_lm_eval_pair(self.baseline, self.candidate, "acc")

    def test_invalid_api_options_and_metadata_as_metric(self):
        for metric in [None, "", " ", "doc_id", "filter", "doc_hash", "metrics"]:
            with self.subTest(metric=metric), self.assertRaisesRegex(ValueError, "metric"):
                read_lm_eval_pair(self.baseline, self.candidate, metric)
        for name in ["", " ", 1, "a\nb"]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "filter_name"):
                read_lm_eval_pair(self.baseline, self.candidate, "acc", name)


if __name__ == "__main__":
    unittest.main()
