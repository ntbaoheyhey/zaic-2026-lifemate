import json
import tempfile
import unittest
from pathlib import Path

from v20_score_g0 import collect_panel, fit_verdict, teacher_metric


class V20ScoreTests(unittest.TestCase):
    def test_failed_teacher_forward_stays_in_denominator(self):
        panel = {
            "complete": True,
            "traces": {
                "a": {
                    "teacher_forced": [
                        {"message_index": 2, "current": True, "exact_action": True}
                    ]
                },
                "b": {"timed_out": True},
            },
        }
        result = teacher_metric(panel, {"a": {2: True}, "b": {2: True}})
        self.assertEqual(result["exact_action_percent"], 50)
        self.assertEqual(result["targets"], 2)

    def test_partial_cannot_pass_and_fixed_boundary_is_inclusive(self):
        teacher = {"complete_sources": True, "exact_action_percent": 95}
        self.assertEqual(fit_verdict(teacher, {"complete": False}), "INCOMPLETE")
        self.assertEqual(fit_verdict(teacher, {"complete": True, "score": 85}), "PASS")
        self.assertEqual(
            fit_verdict(teacher, {"complete": True, "score": 84.9}), "FAIL"
        )

    def test_duplicate_shard_rows_rejected_and_missing_trace_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "predictions.jsonl"
            row = json.dumps({"id": "a"}) + "\n"
            p.write_text(row)
            result = collect_panel([p], ["a"])
            self.assertFalse(result["complete"])
            self.assertEqual(result["missing_trace_ids"], ["a"])
            p.write_text(row * 2)
            with self.assertRaises(ValueError):
                collect_panel([p], ["a"])


if __name__ == "__main__":
    unittest.main()
