"""Reject reordered output, unexplained state changes and early deadline loss."""

import unittest

from v24_release_parity import notebook_comparison, p30_comparison, p50_comparison


class ReleaseParityTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{"id": "a", "tool_calls": [{"name": "read"}, {"name": "write"}],
                      "state_hash": "after-write", "time": 28000},
                     {"id": "b", "tool_calls": [], "state_hash": "initial", "time": 20000}]

    def test_state_hash_difference_is_not_exact_or_a_deadline_prefix(self):
        other = [dict(self.rows[0], state_hash="different"), self.rows[1]]
        self.assertEqual(p50_comparison(self.rows, other, expected=2)["identical"], 1)
        self.assertEqual(len(p30_comparison(self.rows, other, expected=2)["unexpected"]), 1)

    def test_only_strict_prefix_on_slow_sample_is_permitted(self):
        prefix = dict(self.rows[0], tool_calls=[{"name": "read"}], state_hash="before-write", time=27000)
        result = p30_comparison(self.rows, [prefix, self.rows[1]], expected=2)
        self.assertEqual(len(result["deadline_prefixes"]), 1)
        fast = [dict(self.rows[0], time=26000), self.rows[1]]
        self.assertEqual(len(p30_comparison(fast, [prefix, self.rows[1]], expected=2)["unexpected"]), 1)

    def test_order_coverage_and_independent_time_are_explicit(self):
        with self.assertRaises(ValueError):
            p50_comparison(self.rows, list(reversed(self.rows)), expected=2)
        with self.assertRaises(ValueError):
            p50_comparison(self.rows, self.rows[:1], expected=2)
        notebook = [dict(r, time=r["time"] + 1) for r in self.rows]
        report = notebook_comparison(self.rows, notebook, expected=2)
        self.assertTrue(report["all_predictions_identical"])
        self.assertFalse(report["all_fields_equal"])


if __name__ == "__main__":
    unittest.main()
