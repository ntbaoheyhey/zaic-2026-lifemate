import copy
import unittest

from score_repeat_best_audio import agreement, repeat_decision


class RepeatMeasurementTests(unittest.TestCase):
    def test_two_point_boundary_and_gate_flip_stop_further_experiments(self):
        gates = [{"checks": {"timeouts_do_not_increase": True}}] * 2
        reports = [
            {"score": 30.0, "execution_errors": 0},
            {"score": 32.0, "execution_errors": 0},
        ]
        decision = repeat_decision({"delta_points": 2.0}, reports, gates)
        self.assertEqual(decision["decision"], "investigate_measurement")
        self.assertAlmostEqual(decision["repeat_score_variance_points_squared"], 2.0)
        reports[1]["score"] = 30.0
        gates = [gates[0], {"checks": {"timeouts_do_not_increase": False}}]
        decision = repeat_decision({"delta_points": 0}, reports, gates)
        self.assertEqual(decision["decision"], "investigate_measurement")
        self.assertFalse(decision["best_updated"])
        with self.assertRaises(ValueError):
            repeat_decision({"delta_points": 0}, reports[:1], gates[:1])

    def test_equal_score_does_not_hide_actual_call_or_timeout_disagreement(self):
        pred = [{"id": "a", "tool_calls": [], "state_hash": "s"}]
        other = copy.deepcopy(pred)
        other[0]["tool_calls"] = [{"name": "lookup", "arguments": {}}]
        traces = [[{"id": "a", "timed_out": False}], [{"id": "a", "timed_out": True}]]
        metric = {"details": [{"id": "a", "score": 0, "state_match": True}]}
        report = agreement([pred, other], traces, [metric, metric])
        self.assertEqual(report["different_counts"]["ordered_actual_calls"], 1)
        self.assertEqual(report["different_counts"]["timeout"], 1)
        self.assertNotIn("effective_score", report["different_counts"])
        other[0]["id"] = "b"
        with self.assertRaisesRegex(ValueError, "sample order"):
            agreement([pred, other], traces, [metric, metric])


if __name__ == "__main__":
    unittest.main()
