import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from read_call_gap import gaps, matched_gold_indices, read_role

CATALOG = {
    "fixture.lookup": {"kind": "read", "parameters": {"properties": {"key": {}}}},
    "fixture.update": {"kind": "write", "parameters": {"properties": {}}},
}


def read(key=1):
    return {"name": "fixture.lookup", "arguments": {"key": key}}


class ReadCallGapTests(unittest.TestCase):
    def test_duplicate_gold_needs_distinct_actual_calls(self):
        self.assertEqual(
            len(matched_gold_indices([read()], [read(), read()], CATALOG)), 1
        )
        self.assertEqual(
            matched_gold_indices([read(2), read(1)], [read(1), read(2)], CATALOG),
            {0, 1},
        )

    def test_role_uses_call_kind_and_order(self):
        calls = [read(), {"name": "fixture.update", "arguments": {}}, read()]
        self.assertEqual(read_role(calls, 0, CATALOG), "before_write")
        self.assertEqual(read_role(calls, 2, CATALOG), "after_write")
        self.assertEqual(read_role([read()], 0, CATALOG), "information_only")

    def test_distinguishes_missing_name_and_arguments_without_exporting_samples(self):
        rows = [{"id": "synthetic", "label": {"tool_calls": [read(1), read(2)]}}]
        predictions = [{"id": "synthetic", "tool_calls": [read(3)]}]
        traces = [
            {"id": "synthetic", "executed_call_count": 1, "stop_reason": "final_text"}
        ]
        metrics = {"details": [{"id": "synthetic", "state_match": True, "score": 0.0}]}
        report = gaps(rows, predictions, traces, metrics, CATALOG)
        self.assertEqual(report["unmatched_read_calls"], 2)
        self.assertEqual(report["read_name_or_count_absent"], 1)
        self.assertEqual(report["read_arguments_mismatched"], 1)
        self.assertNotIn("id", report)
        with self.assertRaises(ValueError):
            gaps(rows, predictions, [], metrics, CATALOG)
