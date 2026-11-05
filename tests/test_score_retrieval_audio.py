import copy
import unittest

import test_cuda_gate_report as fixtures
from score_retrieval_audio import expected_pin, verify_arm, verify_progress


class RetrievalEvidenceTests(unittest.TestCase):
    def fixture(self, arm="main-bm25"):
        data = fixtures.CudaGateReportTests().fixture(20)
        package = data[4]
        package["fewshot"]["runtime_pin"] = {"hash": "portable"}
        package["files_sha256"].update(
            {
                "scripts/l10_dynamic_fewshot.py": "bm25-bytes",
                "scripts/p11_fewshot_policy.py": "policy-bytes",
                "configs/retrieval-policy.json": "calibration-bytes",
            }
        )
        data[3]["source_sha256"] = copy.deepcopy(package["files_sha256"])
        for trace in data[1]:
            trace.update(retrieval_arm=arm, retrieval_pin=expected_pin(package, arm))
        return data

    def test_each_arm_requires_its_exact_policy_without_mutating_evidence(self):
        for arm in ("main-e5", "main-bm25", "main-quota", "main-anchor"):
            data = self.fixture(arm)
            before = copy.deepcopy(data)
            self.assertEqual(verify_arm(*data, arm)["samples"], 20)
            self.assertEqual(data, before)
            data[1][0]["retrieval_arm"] = "other"
            with self.assertRaisesRegex(ValueError, "retrieval arm"):
                verify_arm(*data, arm)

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
