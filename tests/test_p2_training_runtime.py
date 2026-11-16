import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from p2_train_lora_cuda import quantization_mode
from p2_training_runtime import (
    advance_progress,
    evaluation_due,
    validated_initial_scale,
)


class RecoveryTests(unittest.TestCase):
    def test_nf4_accepts_both_audited_caps_with_the_same_pinned_layout(self):
        config = {
            "base_quantization": "nf4",
            "bitsandbytes_version": "0.50.2",
            "cuda_placement": "two-gpu-layer-split",
            "expected_base_parameters": 100,
            "max_seq_length": 6144,
        }
        for cap in (6144, 8072):
            self.assertEqual(
                quantization_mode({**config, "max_seq_length": cap}), "nf4"
            )
        for change in (
            {"max_seq_length": 8192},
            {"bitsandbytes_version": "different"},
            {"cuda_placement": "single"},
            {"expected_base_parameters": 0},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                quantization_mode({**config, **change})

    def test_eval_every_fifty_successful_updates_and_final_partial_batch(self):
        for step, due in [
            (0, False),
            (49, False),
            (50, True),
            (51, False),
            (100, True),
        ]:
            progress = {"optimizer_updates": step, "finished": False}
            self.assertEqual(evaluation_due(progress, False), due)
            self.assertFalse(evaluation_due(progress, True))
        self.assertTrue(
            evaluation_due({"optimizer_updates": 307, "finished": True}, False)
        )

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
