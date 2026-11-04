import copy
import unittest

import test_cuda_gate_report as fixtures
from score_paired_main_audio import retention, verify_arm


class MainPairEvidenceTests(unittest.TestCase):
    def fixture(self, budget):
        data = fixtures.CudaGateReportTests().fixture(20)
        data[3]["config"]["controller"]["fewshot_token_budget"] = budget
        for trace in data[1]:
            trace["pair_fewshot_token_budget"] = budget
        return data

    def test_zero_is_explicit_ablation_without_rewriting_raw_evidence(self):
        data = self.fixture(0)
        original = copy.deepcopy(data)
        result = verify_arm(*data, "main-fs0")
        self.assertEqual(result["samples"], 20)
        self.assertEqual(data, original)

    def test_mislabeled_arm_and_unrelated_controller_changes_fail(self):
        data = self.fixture(2048)
        with self.assertRaisesRegex(ValueError, "budget"):
            verify_arm(*data, "main-fs0")
        data = self.fixture(0)
        data[3]["config"]["controller"]["max_tokens"] += 1
        with self.assertRaisesRegex(ValueError, "budget"):
            verify_arm(*data, "main-fs0")

    def test_worker_disagreement_and_source_drift_fail(self):
        data = self.fixture(0)
        data[1][0]["pair_fewshot_token_budget"] = 2048
        with self.assertRaisesRegex(ValueError, "Worker trace"):
            verify_arm(*data, "main-fs0")
        data = self.fixture(0)
        data[3]["source_sha256"] = {"changed": "bytes"}
        with self.assertRaisesRegex(ValueError, "provenance"):
            verify_arm(*data, "main-fs0")

    def test_gain_does_not_bypass_empty_or_timeout_limits(self):
        control = {"timeouts": 10}
        candidate = {"timeouts": 13, "execution_errors": 0}
        pair = {"delta_points": 2, "ci95": [-1, 5]}
        self.assertTrue(retention(control, candidate, pair, 5, 3)["passed"])
        self.assertFalse(retention(control, candidate, pair, 5, 2)["passed"])
        candidate["timeouts"] = 14
        self.assertFalse(retention(control, candidate, pair, 5, 5)["passed"])
        candidate["timeouts"] = 10
        pair["delta_points"] = 1
        self.assertFalse(retention(control, candidate, pair, 5, 5)["passed"])
