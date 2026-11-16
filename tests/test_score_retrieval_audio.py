import copy
import unittest

import test_cuda_gate_report as fixtures
from score_retrieval_audio import (
    expected_pin,
    retention_v11,
    verify_arm,
    verify_progress,
)


class RetrievalEvidenceTests(unittest.TestCase):
    def test_v11_rejects_even_one_extra_timeout(self):
        control = {"timeouts": 3}
        candidate = {"timeouts": 4, "execution_errors": 0}
        pair = {"delta_points": 5, "ci95": [1, 9]}
        result = retention_v11(control, candidate, pair, 7, 7)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["timeouts_do_not_increase"])
        candidate["timeouts"] = 3
        self.assertTrue(retention_v11(control, candidate, pair, 7, 7)["passed"])

    def test_v11_requires_two_points_even_when_ci_is_positive(self):
        control = {"timeouts": 3}
        candidate = {"timeouts": 2, "execution_errors": 0}
        pair = {"delta_points": 1.99, "ci95": [0.5, 3]}
        self.assertFalse(retention_v11(control, candidate, pair, 7, 7)["passed"])
        pair.update(delta_points=2, ci95=[-0.5, 4.5])
        self.assertTrue(retention_v11(control, candidate, pair, 7, 7)["passed"])

    def test_v11_empty_and_execution_guards_still_apply(self):
        control = {"timeouts": 3}
        candidate = {"timeouts": 0, "execution_errors": 0}
        pair = {"delta_points": 5, "ci95": [1, 9]}
        self.assertTrue(retention_v11(control, candidate, pair, 7, 5)["passed"])
        self.assertFalse(retention_v11(control, candidate, pair, 7, 4)["passed"])
        candidate["execution_errors"] = 1
        result = retention_v11(control, candidate, pair, 7, 7)
        self.assertFalse(result["passed"])
        self.assertFalse(result["best_updated"])

    def fixture(self, arm="main-bm25"):
        data = fixtures.CudaGateReportTests().fixture(20)
        package = data[4]
        package["fewshot"]["runtime_pin"] = {"hash": "portable"}
        package["files_sha256"].update(
            {
                "scripts/l10_dynamic_fewshot.py": "bm25-bytes",
                "scripts/p11_fewshot_policy.py": "policy-bytes",
                "scripts/p11_mmr_quota.py": "mmr-bytes",
                "scripts/p11_reverse_fewshot.py": "reverse-bytes",
                "configs/retrieval-policy.json": "calibration-bytes",
            }
        )
        data[3]["source_sha256"] = copy.deepcopy(package["files_sha256"])
        for trace in data[1]:
            trace.update(retrieval_arm=arm, retrieval_pin=expected_pin(package, arm))
            if arm == "main-bm25-reverse":
                trace["fewshot"] = {
                    "turns": [
                        {
                            "source_ids": ["nearest", "second"],
                            "rendered_source_ids": ["second", "nearest"],
                            "prompt_tokens": 100,
                            "rendered_prompt_tokens": 100,
                        }
                    ]
                }
        return data

    def test_each_arm_requires_its_exact_policy_without_mutating_evidence(self):
        for arm in (
            "main-e5",
            "main-bm25",
            "main-quota",
            "main-anchor",
            "main-mmr-quota",
            "main-bm25-reverse",
        ):
            data = self.fixture(arm)
            before = copy.deepcopy(data)
            self.assertEqual(verify_arm(*data, arm)["samples"], 20)
            self.assertEqual(data, before)
            data[1][0]["retrieval_arm"] = "other"
            with self.assertRaisesRegex(ValueError, "retrieval arm"):
                verify_arm(*data, arm)

    def test_mmr_parameter_or_source_changes_are_rejected(self):
        for key, value in (
            ("mmr_lambda", 0.5),
            ("quota_max_empty", 2),
            ("policy_source_sha256", "other"),
        ):
            data = self.fixture("main-mmr-quota")
            data[1][0]["retrieval_pin"][key] = value
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "policy differs"),
            ):
                verify_arm(*data, "main-mmr-quota")

    def test_reverse_requires_actual_rendered_order_and_token_evidence(self):
        for change in (
            {"rendered_source_ids": ["nearest", "second"]},
            {"rendered_prompt_tokens": 101},
            {"rendered_source_ids": None},
        ):
            data = self.fixture("main-bm25-reverse")
            data[1][0]["fewshot"]["turns"][0].update(change)
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "rendered evidence"),
            ):
                verify_arm(*data, "main-bm25-reverse")
        data = self.fixture("main-bm25-reverse")
        data[1][0].pop("fewshot")
        with self.assertRaisesRegex(ValueError, "fewshot evidence"):
            verify_arm(*data, "main-bm25-reverse")

    def test_policy_calibration_and_source_tampering_rejected(self):
        data = self.fixture("main-quota")
        data[1][0]["retrieval_pin"]["calibration_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "policy differs"):
            verify_arm(*data, "main-quota")
        data = self.fixture()
        data[3]["source_sha256"] = {}
        with self.assertRaisesRegex(ValueError, "provenance"):
            verify_arm(*data, "main-bm25")

    def test_successful_missing_tag_is_rejected(self):
        data = self.fixture()
        data[1][0].pop("retrieval_pin")
        with self.assertRaisesRegex(ValueError, "policy differs"):
            verify_arm(*data, "main-bm25")

    def test_interruption_does_not_authorize_wrong_arm_tag(self):
        data = self.fixture()
        data[1][0].update(timed_out=True, retrieval_arm="main-e5")
        with self.assertRaisesRegex(ValueError, "policy differs"):
            verify_arm(*data, "main-bm25")

    def progress_fixture(self):
        evidence = {
            "main-bm25": {
                "platform": "mac-mlx",
                "partition": "dev-A",
                "input_mode": "audio",
                "control_id": "main-e5",
                "samples": 152,
                "source_verified": True,
                "delta_points": 3,
                "ci95": [1, 5],
                "false_empty_candidate": 8,
                "false_empty_control": 8,
            }
        }
        arms = ["main-e5", "main-bm25"]
        record = {
            "mac_qualification": evidence,
            "runtime_reference": {"fixed": "runtime"},
            "stages": [{"phase": "audio152", "samples": 152, "arms": arms}],
        }
        progress = {
            "arms": arms,
            "smoke_only": False,
            "shared_model_worker": True,
            "runtime": record["runtime_reference"],
            "stages": [{"arm": arm, "samples": 152} for arm in arms],
        }
        return record, progress

    def test_complete_ordered_progress_required(self):
        record, progress = self.progress_fixture()
        self.assertEqual(verify_progress(record, progress), ["main-e5", "main-bm25"])
        for changed in (
            {"smoke_only": True},
            {"shared_model_worker": False},
            {"runtime": {}},
            {"stages": progress["stages"][::-1]},
            {"stages": progress["stages"][:1]},
        ):
            with (
                self.subTest(changed=changed),
                self.assertRaisesRegex(ValueError, "complete ordered"),
            ):
                verify_progress(record, {**progress, **changed})
        record["mac_qualification"]["main-bm25"]["false_empty_candidate"] = 11
        with self.assertRaisesRegex(ValueError, "Mac qualification"):
            verify_progress(record, progress)

    def test_arm_order_comes_from_frozen_stage_not_json_object_order(self):
        record, progress = self.progress_fixture()
        evidence = copy.deepcopy(record["mac_qualification"]["main-bm25"])
        record["mac_qualification"] = {
            "main-quota": evidence,
            **record["mac_qualification"],
        }
        record["stages"][0]["arms"] = ["main-e5", "main-bm25", "main-quota"]
        progress["arms"] = record["stages"][0]["arms"]
        progress["stages"].append({"arm": "main-quota", "samples": 152})
        self.assertEqual(verify_progress(record, progress), progress["arms"])
