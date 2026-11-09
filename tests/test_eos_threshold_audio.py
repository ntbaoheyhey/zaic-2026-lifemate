import copy
import unittest

from eos_threshold_audio import FirstDecision, validate_calibration


class FirstDecisionTests(unittest.TestCase):
    def test_threshold_is_strict_and_policy_runs_only_at_step_zero(self):
        decision = FirstDecision(0.8, [2, 3], 4)
        self.assertEqual(decision.select(0.8, 0.2, 2), 4)
        later_scores = object()
        self.assertIs(decision(None, later_scores), later_scores)
        with self.assertRaises(ValueError):
            decision.select(0.9, 0.1, 2)
        other_sample = FirstDecision(0.8, [2, 3], 4)
        self.assertEqual(other_sample.select(0.8001, 0.1999, 3), 3)
        self.assertTrue(other_sample.evidence["stop"])

    def test_missing_or_unsafe_calibration_never_launches(self):
        good = {
            "status": "local-calibration-candidate-needs-S2-S3",
            "sources": 402,
            "false_forced_empty_limit": 2,
            "false_forced_empty": 1,
            "tau": 0.8,
        }
        self.assertEqual(validate_calibration(good), 0.8)
        for key, value in (
            ("sources", 401),
            ("tau", -1),
            ("tau", float("nan")),
            ("false_forced_empty", 3),
            ("false_forced_empty_limit", 3),
        ):
            bad = copy.deepcopy(good)
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_calibration(bad)

    def test_invalid_decisions_fail_closed(self):
        for tau in (-1, float("nan"), 1.1):
            with self.assertRaises(ValueError):
                FirstDecision(tau, [2], 4)
        with self.assertRaises(ValueError):
            FirstDecision(0.8, [2], 2)
        decision = FirstDecision(0.8, [2], 4)
        with self.assertRaises(ValueError):
            decision.select(float("nan"), 0.5, 2)
        self.assertIsNone(decision.evidence)
