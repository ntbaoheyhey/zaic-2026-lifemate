import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from p2_training_runtime import advance_progress, validated_initial_scale


class RecoveryTests(unittest.TestCase):
    def test_overflow_retries_same_examples_even_at_epoch_end(self):
        before = {"step": 2, "optimizer_updates": 1, "cursor": 8, "finished": False}
        after = advance_progress(before, 8, 12, 12, True)
        self.assertEqual(after["cursor"], 8)
        self.assertEqual(after["optimizer_updates"], 1)
        self.assertFalse(after["finished"])
        self.assertEqual(before["step"], 2)
        success = advance_progress(after, 8, 12, 12, False)
        self.assertEqual(success["optimizer_updates"], 2)
        self.assertEqual(success["cursor"], 12)
        self.assertTrue(success["finished"])

    def test_reject_nonfinite_or_invalid_loss_scale(self):
        self.assertEqual(validated_initial_scale(128), 128.0)
        for value in (True, None, "128", 0, -1, float("inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError)):
                validated_initial_scale(value)
