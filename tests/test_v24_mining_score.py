import json
import tempfile
import unittest
from pathlib import Path

from v24_mining_score import outcomes, paired_rows


class MiningScoreTests(unittest.TestCase):
    def test_partial_rows_are_unobserved_and_torn_last_line_is_not_a_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "mining-p0.jsonl").write_text('{"id":"syn-0"}\n{"id":')
            (root / "mining-p0.traces.jsonl").write_text('{"id":"syn-0"}\n')
            (root / "mining-p1.jsonl").write_text('{"id":"syn-1"}\n')
            ids, panel = paired_rows(root, ["syn-0", "syn-1", "syn-2"])
            self.assertEqual(ids, ["syn-0"])
            self.assertEqual(list(panel["predictions"]), ids)
            self.assertEqual(list(panel["traces"]), ids)
            (root / "mining-p1.jsonl").write_text('{"id":"syn-0"}\n')
            with self.assertRaisesRegex(ValueError, "duplicate"):
                paired_rows(root, ["syn-0", "syn-1"])
            with self.assertRaisesRegex(ValueError, "synthetic"):
                paired_rows(root, ["public_1"])

    def test_state_errors_and_watchdog_failures_cannot_be_easy_examples(self):
        base = {
            "id": "syn-0",
            "state_match": True,
            "score_with_recorded_timeouts": 1,
            "timed_out": False,
            "execution_error": False,
            "elapsed_seconds": 5,
        }
        details = [
            base,
            {**base, "id": "syn-1", "state_match": False},
            {**base, "id": "syn-2", "timed_out": True},
            {**base, "id": "syn-3", "execution_error": True},
            {**base, "id": "syn-4", "score_with_recorded_timeouts": 0.8},
        ]
        rows = outcomes(details, "fixture-job")
        self.assertEqual([row["passed"] for row in rows], [True, False, False, False, False])
        self.assertNotIn("label", json.dumps(rows))


if __name__ == "__main__":
    unittest.main()
