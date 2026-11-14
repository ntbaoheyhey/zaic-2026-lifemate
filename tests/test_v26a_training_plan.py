import copy
import json
import tempfile
import unittest
from pathlib import Path

import test_v26a_training_worker as worker_tests
from v22_assets import externalize
from v22_jobs import seal
from v26a_kaggle import sealed
from v26a_training_plan import approved_review, sha, training_config, validate_rows

from lifemate.run_io import atomic_json


class G1PlanTests(unittest.TestCase):
    def review_fixture(self):
        arm = {"training_sha256": "approved-training", "rows": 2600, "seed": 2}
        request = {
            "arms": ["G1c"],
            "time": "2030-01-01T02:00:00+07:00",
            "report_sha256": "report-pin",
            "counts_and_pins": {"G1c": arm},
        }
        response = {
            "updated_at": "2030-01-01T02:10:00+07:00",
            "g1_leak_verdict": "GO",
        }
        return request, response, {"arms": {"G1c": arm}}

    def test_only_fresh_final_go_answers_the_exact_arm_request(self):
        request, response, report = self.review_fixture()
        review = approved_review(request, response, report, "G1c", "report-pin")
        self.assertEqual(review["training_sha256"], "approved-training")
        for change in (
            {"g1_leak_verdict": None, "g1_error_table_review": "GO"},
            {"updated_at": "2030-01-01T01:59:00+07:00"},
            {"g1_leak_verdict": {"verdict": "GO", "arms": ["G1a"]}},
            {"g1_leak_verdict": {"verdict": "GO", "arms_report_sha256": "other"}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                approved_review(
                    request, {**response, **change}, report, "G1c", "report-pin"
                )
        changed = copy.deepcopy(report)
        changed["arms"]["G1c"]["training_sha256"] = "new-data"
        with self.assertRaises(ValueError):
            approved_review(request, response, changed, "G1c", "report-pin")

    def test_one_pass_preserves_arm_seed_and_bounds_the_training_schedule(self):
        _, _, report = self.review_fixture()
        config = training_config("fixture", "G1c", report, {"alpha": 1})
        self.assertEqual(config["arm"]["seed"], 2)
        self.assertEqual(config["arm"]["datasets"], {"G1_MIX": "all"})
        self.assertEqual(config["arm"]["epochs"], 1)
        self.assertEqual(config["planned_updates"], 650)
        self.assertEqual(config["initial_loss_scale"], 256)

    def test_masked_assistant_rows_pass_but_user_loss_or_test_ancestry_fails(self):
        row = {
            "id": "invented_fixture",
            "input_ids": [1, 2, 3, 4],
            "labels": [-100, -100, 3, -100],
            "spans": [{"start": 2, "end": 4}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "training.jsonl"
            for change, valid in (
                ({}, True),
                ({"labels": [1, -100, 3, -100]}, False),
                ({"parent_id": "public_test_fixture"}, False),
            ):
                path.write_text(json.dumps({**row, **change}) + "\n")
                expected = {"rows": 1, "training_sha256": sha(path)}
                if valid:
                    self.assertEqual(validate_rows(path, expected), 1)
                else:
                    with self.assertRaises(ValueError):
                        validate_rows(path, expected)

    def test_shared_training_payload_is_validated_before_staging(self):
        plan = worker_tests.G1TrainingContractTest().plan()
        plan["job"] = "v26a-fixture"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / plan["job"]
            packed = externalize(plan, root / "shared-assets")
            pre = seal(packed, b"# invented worker", root / "launch")
            pre.update(panel="G1_TRAIN", passed=True)
            atomic_json(root / "launch/cpu-preflight.json", pre)
            self.assertTrue(sealed(root / "launch")[0]["training"])
            asset = root / "shared-assets" / packed["external_assets"][0]["name"]
            asset.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                sealed(root / "launch")


if __name__ == "__main__":
    unittest.main()
