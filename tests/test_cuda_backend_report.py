import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_backend_report import arm_report, verify_paired_metadata


class CudaBackendReportTests(unittest.TestCase):
    def rows(self):
        ids = [f"synthetic-{i}" for i in range(20)]
        predictions = [
            {"id": sid, "tool_calls": [], "state_hash": "same"} for sid in ids
        ]
        traces = [
            {
                "id": sid,
                "elapsed_seconds": i + 1,
                "timed_out": i == 19,
                "memory": {"cuda_peak_allocated_gib": 10},
                "trace": [{"prefill_seconds": 0.5, "generate_seconds": 0.1}],
            }
            for i, sid in enumerate(ids)
        ]
        return ids, predictions, traces

    def test_paired_metrics_keep_timeouts_and_exact_ordered_parity(self):
        ids, predictions, traces = self.rows()
        reference = copy.deepcopy(predictions)
        reference[0]["state_hash"] = "different"
        report = arm_report(predictions, traces, reference, ids)
        self.assertEqual(report["p95_seconds"], 19)
        self.assertEqual(report["timeouts"], 1)
        self.assertEqual(report["parity_mac"]["state_hash_equal"], 19)
        self.assertEqual(report["parity_mac"]["ordered_calls_equal"], 20)
        self.assertEqual(
            report["generation_timing"]["prefill_seconds"]["total_seconds"], 10
        )
        self.assertFalse(report["quality_gate_passed"])

    def test_smoke_incomplete_and_reordered_runs_cannot_select_backend(self):
        ids, predictions, traces = self.rows()
        for chosen, rows in [
            (ids[:2], predictions[:2]),
            (ids, predictions[:-1]),
            (ids, predictions[::-1]),
        ]:
            with self.assertRaises(ValueError):
                arm_report(rows, traces, predictions, chosen)

    def test_invalid_latency_rejected(self):
        ids, predictions, traces = self.rows()
        traces[0]["elapsed_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            arm_report(predictions, traces, predictions, ids)

    def test_different_cuda_devices_or_models_reject_comparison(self):
        base = {
            "models": {"revision": "pinned"},
            "config": {"device": {"gpu": "T4", "dtype": "fp16"}},
        }
        verify_paired_metadata([base, copy.deepcopy(base)])
        other = copy.deepcopy(base)
        other["config"]["device"]["gpu"] = "other"
        with self.assertRaises(ValueError):
            verify_paired_metadata([base, other])
