"""Reject reordered output, unexplained state changes and early deadline loss."""

import unittest

from v24_release_parity import (
    notebook_comparison,
    notebook_shard,
    p30_comparison,
    p50_comparison,
    production_evidence,
)


class ReleaseParityTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{"id": "a", "tool_calls": [{"name": "read"}, {"name": "write"}],
                      "state_hash": "after-write", "time": 28000},
                     {"id": "b", "tool_calls": [], "state_hash": "initial", "time": 20000}]

    def traces(self, rows):
        return [{"id": row["id"], "elapsed_seconds": row["time"] / 1000,
                 "watchdog_seconds": 30, "execution_error": False,
                 "state_hash_known": True, "actual_calls_complete": True,
                 "tool_completion_known": True, "stop_reason": "soft_deadline",
                 "soft_deadline_reached": True} for row in rows]

    def test_state_hash_difference_is_not_exact_or_a_deadline_prefix(self):
        other = [dict(self.rows[0], state_hash="different"), self.rows[1]]
        self.assertEqual(p50_comparison(self.rows, other, expected=2)["identical"], 1)
        self.assertEqual(len(p30_comparison(self.rows, other, expected=2)["unexpected"]), 1)

    def test_only_strict_prefix_on_slow_sample_is_permitted(self):
        prefix = dict(self.rows[0], tool_calls=[{"name": "read"}], state_hash="before-write", time=27000)
        rows = [prefix, self.rows[1]]
        result = p30_comparison(self.rows, rows, expected=2, traces=self.traces(rows))
        self.assertEqual(len(result["deadline_prefixes"]), 1)
        self.assertTrue(result["production_evidence_pass"])
        fast = [dict(self.rows[0], time=26000), self.rows[1]]
        self.assertEqual(len(p30_comparison(fast, rows, expected=2,
                                           traces=self.traces(rows))["unexpected"]), 1)

    def test_prefix_without_deadline_evidence_is_not_permitted(self):
        prefix = dict(self.rows[0], tool_calls=[], state_hash="initial", time=27000)
        rows = [prefix, self.rows[1]]
        for traces in (None, [dict(t, stop_reason="done") for t in self.traces(rows)]):
            result = p30_comparison(self.rows, rows, expected=2, traces=traces)
            self.assertEqual(len(result["unexpected"]), 1)
            self.assertFalse(result["production_evidence_pass"])

    def test_fractional_overrun_cannot_hide_in_truncated_milliseconds(self):
        rows = [dict(self.rows[0], time=30000), self.rows[1]]
        traces = self.traces(rows)
        traces[0]["elapsed_seconds"] = 30.0009
        issues = production_evidence(rows, traces)
        self.assertEqual(issues[0]["reasons"], ["hard_deadline_exceeded_or_unknown"])

    def test_identical_predictions_still_require_valid_runtime_evidence(self):
        for key, value in (("elapsed_seconds", 28.1), ("watchdog_seconds", 50),
                           ("execution_error", True), ("state_hash_known", False),
                           ("actual_calls_complete", False), ("tool_completion_known", False)):
            with self.subTest(key=key):
                traces = self.traces(self.rows)
                traces[0][key] = value
                result = p30_comparison(self.rows, self.rows, expected=2, traces=traces)
                self.assertEqual(result["identical"], 2)
                self.assertFalse(result["production_evidence_pass"])
        with self.assertRaises(ValueError):
            production_evidence(self.rows, list(reversed(self.traces(self.rows))))

    def test_order_coverage_and_independent_time_are_explicit(self):
        with self.assertRaises(ValueError):
            p50_comparison(self.rows, list(reversed(self.rows)), expected=2)
        with self.assertRaises(ValueError):
            p50_comparison(self.rows, self.rows[:1], expected=2)
        notebook = [dict(r, time=r["time"] + 1) for r in self.rows]
        report = notebook_comparison(self.rows, notebook, expected=2)
        self.assertTrue(report["all_predictions_identical"])
        self.assertFalse(report["all_fields_equal"])

    def test_notebook_requires_a_complete_identified_shard(self):
        panel = [dict(self.rows[0], id=str(i)) for i in range(634)]
        for index, start in enumerate((0, 317)):
            cli = panel[start:start + 317]
            notebook = [dict(row, time=row["time"] + 1) for row in cli]
            report = notebook_shard(cli, notebook, panel)
            self.assertEqual(report["shard_index"], index)
            self.assertTrue(report["all_predictions_identical"])
            self.assertTrue(report["full_shard_verified"])
        with self.assertRaises(ValueError):
            notebook_shard(panel[:1], panel[:1], panel)
        with self.assertRaises(ValueError):
            notebook_shard(panel[1:318], panel[1:318], panel)
        with self.assertRaises(ValueError):
            notebook_shard(panel[:317], panel[:317], panel[:633])


if __name__ == "__main__":
    unittest.main()
