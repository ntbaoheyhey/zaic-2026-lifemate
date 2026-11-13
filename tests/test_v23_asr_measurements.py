import json
import unittest

from v23_asr_measurements import (
    augmentation_epoch_row,
    augmentation_gate,
    latency_summary,
    live_augmentation_epochs,
)


class ASRMeasurementsTests(unittest.TestCase):
    def test_b7_uses_602_and_empty_gate_instead_of_shipping_663(self):
        self.assertTrue(augmentation_gate(0.0602, 0))
        self.assertFalse(augmentation_gate(0.0602001, 0))
        self.assertFalse(augmentation_gate(0.063, 0))
        self.assertFalse(augmentation_gate(0.059, 1))
        with self.assertRaises(ValueError):
            augmentation_gate(float("nan"), 0)

    def test_live_epochs_are_idempotent_and_not_smoke_or_partial_json(self):
        metric = {"epoch": 1, "clips": 534, "empty": 0, "cer": 0.08, "step": 282, "skipped": 0}
        full = "W-PM best.json " + json.dumps(metric)
        log = 'W-PM smoke.json {"clips":8}\n' + full + "\n" + full
        log += '\nW-PM best.json {"epoch":2'
        self.assertEqual(live_augmentation_epochs(log), [metric])
        row = augmentation_epoch_row(metric, "job", "now")
        self.assertEqual(row["empty"], 0)
        with self.assertRaises(ValueError):
            augmentation_epoch_row({**metric, "clips": 8}, "job", "now")
        with self.assertRaises(ValueError):
            live_augmentation_epochs(full + "\nW-PM best.json " + json.dumps({**metric, "empty": 1}))

    def test_latency_pairs_asr_and_llm_on_each_sample(self):
        rows = [
            {"elapsed_seconds": 41, "asr_seconds": 20, "agent_elapsed_seconds": 20},
            {"elapsed_seconds": 36, "asr_seconds": 5, "agent_elapsed_seconds": 30},
        ]
        result = latency_summary(rows, expected=2)
        self.assertEqual(result["slowest_sample_asr_seconds"], 20)
        self.assertEqual(result["a30_asr_scaled_plus_llm_t4_max"], 32)
        self.assertEqual(result["a30_asr_scaled_plus_llm_and_overhead_t4_max"], 33)
        self.assertTrue(result["a30_limit_30s_estimated_fit_2_5x"])
        self.assertFalse(result["a30_limit_30s_fit_with_unscaled_llm"])
        self.assertFalse(result["a30_measured"])

    def test_missing_timings_and_timeouts_never_claim_a30_fit(self):
        row = {"elapsed_seconds": 20, "asr_seconds": 2, "agent_elapsed_seconds": 17}
        result = latency_summary([row], expected=1)
        self.assertTrue(result["a30_limit_30s_fit_with_unscaled_llm"])
        for changed in ({**row, "asr_seconds": None}, {**row, "timed_out": True}):
            result = latency_summary([changed], expected=1)
            self.assertFalse(result["a30_limit_30s_estimated_fit_2_5x"])
            self.assertFalse(result["a30_limit_30s_fit_with_unscaled_llm"])
        for changed in ({**row, "asr_seconds": -1}, {**row, "agent_elapsed_seconds": 99}):
            with self.assertRaises(ValueError):
                latency_summary([changed], expected=1)


if __name__ == "__main__":
    unittest.main()
