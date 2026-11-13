import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_public_splice import changed_samples, splice_bytes


class PublicSpliceTests(unittest.TestCase):
    def test_history_change_also_requires_sample_rerun(self):
        reference = [
            {
                "id": "alpha",
                "asr_segments": [
                    {"audio": "old", "text": "hello"},
                    {"audio": "now", "text": "yes"},
                ],
            },
            {"id": "beta", "asr_segments": [{"audio": "other", "text": "no"}]},
        ]
        candidate = {"old": "hello!", "now": "yes", "other": "no"}
        self.assertEqual(changed_samples(reference, candidate), ["alpha"])
        for bad in [
            {k: v for k, v in candidate.items() if k != "old"},
            candidate | {"extra": ""},
        ]:
            with self.assertRaises(ValueError):
                changed_samples(reference, bad)
        with self.assertRaises(ValueError):
            changed_samples(reference + reference, candidate)

    def test_splice_preserves_whitespace_and_row_order(self):
        with tempfile.TemporaryDirectory() as td:
            base, new = Path(td) / "base.jsonl", Path(td) / "new.jsonl"
            alpha = b'{ "id" : "alpha", "tool_calls":[] }\n'
            beta = b'{"id":"beta","tool_calls":[]}\n'
            change = (
                b'{"tool_calls":[{"name":"demo.run","arguments":{}}],"id":"beta"}\n'
            )
            base.write_bytes(alpha + beta)
            new.write_bytes(change)
            payload, report = splice_bytes(base, new, ["beta"])
            self.assertEqual(payload, alpha + change)
            self.assertEqual(report["unchanged_rows_byte_identical"], 1)
            self.assertEqual(report["baseline_empty_calls"], 2)
            self.assertEqual(report["spliced_empty_calls"], 1)
            self.assertFalse(report["actual_calls_verified"])
            for ids in [[], ["alpha"], ["beta", "beta"], ["unknown"]]:
                with self.assertRaises(ValueError):
                    splice_bytes(base, new, ids)
            new.write_bytes(change + change)
            with self.assertRaises(ValueError):
                splice_bytes(base, new, ["beta"])

    def test_empty_changes_keep_entire_baseline_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            base, new = Path(td) / "base.jsonl", Path(td) / "new.jsonl"
            original = b'{ "id":"alpha", "tool_calls":[] }\n'
            base.write_bytes(original)
            new.write_bytes(b"")
            self.assertEqual(splice_bytes(base, new, [])[0], original)


if __name__ == "__main__":
    unittest.main()
