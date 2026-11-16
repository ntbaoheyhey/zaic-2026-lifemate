import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import paired_retrieval_audio as paired
from submission_runtime import HardWatchdog
from test_submission_runtime import SyntheticSample


class RetrievalPairTests(unittest.TestCase):
    def test_rejects_unregistered_duplicate_or_excess_arms(self):
        for arms in ([], ["main-e5"], ["main-quota"] * 2, list(paired.POLICIES) * 2):
            with self.subTest(arms=arms), self.assertRaises(ValueError):
                paired.validate_arms(arms)
        self.assertEqual(
            paired.validate_arms(["main-bm25", "main-anchor"]),
            ["main-e5", "main-bm25", "main-anchor"],
        )

    def test_control_is_restored_after_policy_error(self):
        sample = paired.RetrievalSample.__new__(paired.RetrievalSample)
        sample.banks = {
            arm: SimpleNamespace(pin={"arm": arm})
            for arm in ["main-e5", *paired.POLICIES]
        }
        sample.config = {
            "fewshot_bank": sample.banks["main-e5"],
            "timeout": 30,
            "fewshot_token_budget": 2048,
        }
        original = paired.fewshot.FewShotBackend
        seen = []

        def call(handler, row, publish):
            seen.append(
                (
                    dict(row),
                    handler.config["fewshot_bank"],
                    paired.fewshot.FewShotBackend,
                )
            )
            if row["id"] == "raise":
                raise RuntimeError("synthetic inference error")
            return {"trace": {}}

        with patch.object(paired.ExactPrefixCudaAudioSample, "__call__", call):
            for arm in (
                "main-e5",
                "main-anchor",
                "main-quota",
                "main-bm25",
                "main-mmr-quota",
                "main-bm25-reverse",
                "main-e5",
            ):
                result = sample({"id": arm, "_retrieval_arm": arm}, lambda _: None)
                self.assertEqual(result["trace"]["retrieval_arm"], arm)
                self.assertIs(sample.config["fewshot_bank"], sample.banks["main-e5"])
                self.assertIs(paired.fewshot.FewShotBackend, original)
            with self.assertRaises(RuntimeError):
                sample({"id": "raise", "_retrieval_arm": "main-anchor"}, lambda _: None)
            self.assertIs(sample.config["fewshot_bank"], sample.banks["main-e5"])
            self.assertIs(paired.fewshot.FewShotBackend, original)
            with self.assertRaises(RuntimeError):
                sample(
                    {"id": "raise", "_retrieval_arm": "main-bm25-reverse"},
                    lambda _: None,
                )
            self.assertIs(paired.fewshot.FewShotBackend, original)
        self.assertTrue(all("_retrieval_arm" not in r for r, _, _ in seen))
        self.assertIs(seen[1][2], paired.PolicyBackend)
        self.assertIs(seen[3][2], original)
        self.assertIs(seen[4][2], original)
        self.assertIs(seen[5][2], paired.ReverseBackend)
        self.assertIs(seen[6][2], original)
        self.assertEqual(sample.config["timeout"], 30)
        self.assertEqual(sample.config["fewshot_token_budget"], 2048)

    def test_new_arms_instantiate_exact_frozen_mac_banks(self):
        control = object()

        def initialize(sample, settings):
            sample.config = {"fewshot_token_budget": 2048, "fewshot_bank": control}

        settings = {
            "fewshot": {"directory": "bank", "original_manifest": "membership"},
            "retrieval_arms": ["main-mmr-quota", "main-bm25-reverse"],
        }
        with (
            patch.object(paired.ExactPrefixCudaAudioSample, "__init__", initialize),
            patch.object(paired, "MMRQuotaBank") as mmr,
            patch.object(paired, "ReverseBank") as reverse,
            patch.object(paired, "PolicyBank") as policy,
        ):
            sample = paired.RetrievalSample(settings)
        mmr.assert_called_once_with("bank", "membership")
        reverse.assert_called_once_with("bank", "membership")
        policy.assert_not_called()
        self.assertIs(sample.banks["main-e5"], control)
        self.assertIs(sample.banks["main-mmr-quota"], mmr.return_value)
        self.assertIs(sample.banks["main-bm25-reverse"], reverse.return_value)

    def test_shared_worker_preserves_actual_calls_on_timeout(self):
        factory = lambda handler, settings: HardWatchdog(
            SyntheticSample, settings, seconds=0.15, startup=10
        )
        shared = paired.SharedFactory(["main-bm25"], factory=factory)
        with tempfile.TemporaryDirectory() as tmp:
            settings = {"config": {"timeout": 30}, "model": "pinned"}
            a = shared(SyntheticSample, settings)
            shared.arm = "main-bm25"
            b = shared(SyntheticSample, settings)
            try:
                first = a.run({"id": "one"}, Path(tmp) / "1")
                a.close()
                second = b.run({"id": "two"}, Path(tmp) / "2")
                self.assertEqual(first["trace"]["worker_samples"], 1)
                self.assertEqual(second["trace"]["worker_samples"], 2)
                self.assertEqual(len(shared.worker.load_seconds), 1)
                timeout = b.run({"id": "slow", "mode": "after"}, Path(tmp) / "3")
                self.assertTrue(timeout["trace"]["timed_out"])
                self.assertEqual(len(timeout["prediction"]["tool_calls"]), 1)
                self.assertIsNone(shared.worker.process)
                after = a.run({"id": "after"}, Path(tmp) / "4")
                self.assertEqual(after["trace"]["worker_samples"], 1)
                self.assertEqual(len(shared.worker.load_seconds), 2)
                with self.assertRaisesRegex(ValueError, "changed"):
                    shared(SyntheticSample, {**settings, "model": "different"})
            finally:
                shared.close()


if __name__ == "__main__":
    unittest.main()
