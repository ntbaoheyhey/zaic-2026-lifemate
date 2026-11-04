import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paired_main_audio import (
    ArmWatchdog,
    PairedMainSample,
    SharedFactory,
    check_summary,
)
from submission_runtime import HardWatchdog
from test_submission_runtime import SyntheticSample


class PairedMainTests(unittest.TestCase):
    def test_shared_worker_persists_and_real_timeout_preserves_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = HardWatchdog(SyntheticSample, {}, seconds=0.15, startup=10)
            a, b = ArmWatchdog(worker, 2048), ArmWatchdog(worker, 0)
            try:
                first = a.run({"id": "first"}, Path(tmp) / "0")
                a.close()
                second = b.run({"id": "second"}, Path(tmp) / "1")
                self.assertEqual(first["trace"]["worker_samples"], 1)
                self.assertEqual(second["trace"]["worker_samples"], 2)
                self.assertEqual(len(worker.load_seconds), 1)
                timeout = b.run({"id": "slow", "mode": "after"}, Path(tmp) / "2")
                self.assertTrue(timeout["trace"]["timed_out"])
                self.assertEqual(len(timeout["prediction"]["tool_calls"]), 1)
                self.assertIsNone(worker.process)
                after = a.run({"id": "after"}, Path(tmp) / "3")
                self.assertEqual(after["trace"]["worker_samples"], 1)
                self.assertEqual(len(worker.load_seconds), 2)
            finally:
                worker.close()

    def test_arm_changes_only_bank_and_budget_and_restores_e5(self):
        sample = PairedMainSample.__new__(PairedMainSample)
        sample.bank = object()
        sample.config = {
            "fewshot_bank": sample.bank,
            "fewshot_token_budget": 2048,
            "timeout": 30,
        }
        seen = []

        def fake_call(handler, row, publish):
            seen.append((dict(handler.config), dict(row)))
            return {"trace": {}}

        with patch("paired_main_audio.ExactPrefixCudaAudioSample.__call__", fake_call):
            for budget in (2048, 0, 2048):
                result = sample(
                    {"id": "x", "_pair_fewshot_budget": budget}, lambda _: None
                )
                self.assertEqual(result["trace"]["pair_fewshot_token_budget"], budget)
        self.assertIs(seen[0][0]["fewshot_bank"], sample.bank)
        self.assertIsNone(seen[1][0]["fewshot_bank"])
        self.assertIs(seen[2][0]["fewshot_bank"], sample.bank)
        self.assertTrue(
            all(config["timeout"] == 30 and row == {"id": "x"} for config, row in seen)
        )

    def test_settings_cannot_drift_between_arms(self):
        shared = SharedFactory()
        settings = {
            "config": {"fewshot_token_budget": 2048, "timeout": 30},
            "model": "pin",
        }
        shared(SyntheticSample, settings)
        settings["config"]["fewshot_token_budget"] = 0
        shared(SyntheticSample, settings)
        settings["model"] = "changed"
        with self.assertRaisesRegex(ValueError, "changed"):
            shared(SyntheticSample, settings)
        shared.close()

    def test_smoke_requires_no_errors_and_exact_control_runtime(self):
        report = {
            "samples": 20,
            "execution_errors": 0,
            "gpu_name": "Tesla T4",
            "dtype": "float16",
            "watchdog_seconds": 30,
            "p50_seconds": 1,
            "p95_seconds": 30.1,
            "cuda_peak_observed_gib": 10,
            "torch_version": "pin",
            "cuda_version": "pin",
            "python_version": "pin",
            "packages": {"numpy": "pin"},
            "attention_backend": "memory-efficient",
        }
        reference = check_summary(report, 20)
        for key, value in (
            ("execution_errors", 1),
            ("samples", 19),
            ("torch_version", "changed"),
            ("dtype", "bfloat16"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_summary({**copy.deepcopy(report), key: value}, 20, reference)
