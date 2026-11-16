import base64
import copy
import hashlib
import json
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v26a_training_worker as worker_tests
from v22_assets import expand_assets, externalize
from v22_jobs import seal
from v26a_kaggle import current_review, sealed
from v26a_training_plan import (
    TRAINING_CODE,
    approved_review,
    prepare,
    review_files,
    setup_retry_charge,
    sha,
    training_config,
    validate_rows,
)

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
            "g1_leak_verdict": {
                "status": "GO",
                "request_report_sha256": "report-pin",
                "request_time": request["time"],
            },
        }
        return request, response, {"arms": {"G1c": arm}}

    def test_only_fresh_final_go_answers_the_exact_arm_request(self):
        request, response, report = self.review_fixture()
        review = approved_review(request, response, report, "G1c", "report-pin")
        self.assertEqual(review["training_sha256"], "approved-training")
        for change in (
            {"g1_leak_verdict": "GO"},
            {"g1_leak_verdict": None, "g1_error_table_review": "GO"},
            {"updated_at": "2030-01-01T01:59:00+07:00"},
            {"g1_leak_verdict": {"verdict": "GO", "arms": ["G1a"]}},
            {"g1_leak_verdict": {"verdict": "GO", "arms_report_sha256": "other"}},
            {"g1_leak_verdict": {"status": "GO", "request_report_sha256": "other"}},
            {
                "g1_leak_verdict": {
                    "status": "GO",
                    "request_time": "2030-01-01T01:00:00+07:00",
                }
            },
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                approved_review(
                    request, {**response, **change}, report, "G1c", "report-pin"
                )
        changed = copy.deepcopy(report)
        changed["arms"]["G1c"]["training_sha256"] = "new-data"
        with self.assertRaises(ValueError):
            approved_review(request, response, changed, "G1c", "report-pin")
        response["g1_leak_verdict"] = {
            "status": "GO",
            "time": response["updated_at"],
            "arms": {"G1c": {}},
            "request_report_sha256": "report-pin",
            "request_time": request["time"],
        }
        self.assertEqual(
            approved_review(request, response, report, "G1c", "report-pin")["verdict"],
            "GO",
        )
        for detail in (
            {"final_g1_go": False},
            {"training_authorized": False},
            {"arms": {"G1c": {"status": "NO-GO"}}},
            {"arms": {"G1c": {"training_sha256": "wrong"}}},
        ):
            changed = copy.deepcopy(response)
            changed["g1_leak_verdict"].update(detail)
            with self.subTest(detail=detail), self.assertRaises(ValueError):
                approved_review(request, changed, report, "G1c", "report-pin")

    def test_private_arm_uses_a_separate_request_and_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            bus = Path(tmp) / "outputs/handoff/v22"
            atomic_json(
                bus / "A2C.json",
                {
                    "g1_data_ready": {"arms": ["G1a"]},
                    "g1f_data_ready": {"arms": ["G1f"]},
                },
            )
            atomic_json(bus / "C2A.json", {"g1_leak_verdict": "GO"})
            request, response, report = review_files(tmp, "G1f")
            self.assertEqual(request["arms"], ["G1f"])
            self.assertIsNone(response["g1_leak_verdict"])
            self.assertEqual(report.parent.name, "arms-g1f-v1")
            self.assertEqual(review_files(tmp, "G1a")[1]["g1_leak_verdict"], "GO")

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

    def test_sealed_pilot_round_trip_and_later_c_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            bus = repo / "outputs/handoff/v22"
            folder = bus / "A/g1/arms-v1"
            data = folder / "G1a/training.jsonl"
            data.parent.mkdir(parents=True)
            data.write_text(
                "".join(
                    json.dumps(
                        {
                            "id": f"fixture_{i}",
                            "input_ids": [1, 2],
                            "labels": [-100, 2],
                            "spans": [{"start": 1, "end": 2}],
                        }
                    )
                    + "\n"
                    for i in range(2600)
                )
            )
            controller = b"# invented controller\n"
            arm = {"training_sha256": sha(data), "rows": 2600, "seed": 1}
            report = {
                "arms": {"G1a": arm},
                "formats": {"source_sha256": hashlib.sha256(controller).hexdigest()},
                "template_sha256": "fixture-template",
                "budget": {"finish_by": "2030-01-01T22:00:00+07:00"},
            }
            atomic_json(folder / "arms-report.json", report)
            atomic_json(
                bus / "A2C.json",
                {
                    "g1_data_ready": {
                        "arms": ["G1a"],
                        "time": "2030-01-01T02:00:00+07:00",
                        "report_sha256": sha(folder / "arms-report.json"),
                        "counts_and_pins": {"G1a": arm},
                    }
                },
            )
            atomic_json(
                bus / "C2A.json",
                {
                    "g1_leak_verdict": {
                        "status": "GO",
                        "request_time": "2030-01-01T02:00:00+07:00",
                        "request_report_sha256": sha(folder / "arms-report.json"),
                    },
                    "updated_at": "2030-01-01T02:10:00+07:00",
                },
            )
            source = repo / "source"
            (source / "scripts").mkdir(parents=True)
            for name in TRAINING_CODE:
                (source / "scripts" / name).write_bytes(b"# invented source\n")
            (source / "scripts/v22_worker.py").write_bytes(
                (Path(__file__).parents[1] / "scripts/v22_worker.py").read_bytes()
            )
            spec = {
                "adapter_directory": "checkpoints/c00006188/adapter",
                "alpha": 1,
                "controller": {"date_table": True},
            }
            payloads = {
                "spec.json": json.dumps(spec).encode(),
                "reference.json": json.dumps(
                    {"template_sha256": "fixture-template"}
                ).encode(),
                "src/lifemate/grounding_controller.py": controller,
                "scripts/v22_worker.py": b"# Historical snapshot without run_deadline\n",
            }
            parent = {
                "job": "v26a-parent",
                "authorization": "USER-APPROVED v26-A A3",
                "training": False,
                "hard_wall_seconds": 5400,
                "model": {},
                "packages": {},
                "files": {k: base64.b64encode(v).decode() for k, v in payloads.items()},
                "pins": {k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
            }
            parent_launch = repo / "v26a-parent/launch"
            packed = externalize(parent, parent_launch.parent / "shared-assets")
            pre = seal(packed, b"# invented parent worker", parent_launch)
            pre.update(passed=True, panel="A152", variant="date", checkpoint_spec=spec)
            atomic_json(parent_launch / "cpu-preflight.json", pre)
            output = repo / "v26a-pilot/launch"
            with patch("v26a_training_plan.shutil.disk_usage") as disk:
                disk.return_value.free = 100 * 2**30
                prepare(repo, source, "G1a", parent_launch, output)
            plan, pre, _ = sealed(output)
            expanded = expand_assets(plan, output.parent / "shared-assets")
            runtime = repo / "extracted-worker.py"
            runtime.write_bytes(
                base64.b64decode(expanded["files"]["scripts/v22_worker.py"])
            )
            namespace = runpy.run_path(str(runtime))
            self.assertTrue(callable(namespace["run_deadline"]))
            self.assertEqual(plan["config"]["planned_updates"], 650)
            self.assertEqual(pre["estimate_hours"], 3.5)
            current_review(repo, plan)
            atomic_json(
                bus / "C2A.json",
                {"g1_leak_verdict": "NO_GO", "updated_at": "2030-01-01T02:20:00+07:00"},
            )
            with self.assertRaises(ValueError):
                current_review(repo, plan)

    def test_setup_retry_charges_failure_and_rejects_any_training_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launch, collected = root / "launch", root / "collected"
            atomic_json(
                launch / "plan.local.json",
                {
                    "job": "v26a-fixture",
                    "mode": "pilot",
                    "init_spec": {"parent": "fixed"},
                    "config": {
                        "arm_name": "G1a",
                        "pool_pins": {"G1_MIX": "fixed"},
                        "charged_seconds": 10,
                    },
                },
            )
            atomic_json(
                collected / "wall-result.json", {"exit_code": 1, "elapsed_seconds": 60}
            )
            receipt = {
                "job": "v26a-fixture",
                "remote_status": "ERROR",
                "files_sha256": {
                    "wall-result.json": sha(collected / "wall-result.json"),
                },
            }
            atomic_json(collected / "collection.json", receipt)
            self.assertEqual(setup_retry_charge(launch, "G1a")["charged_seconds"], 70)
            with self.assertRaises(ValueError):
                setup_retry_charge(launch, "G1b")
            receipt["files_sha256"]["fit/input-provenance.json"] = "training-started"
            atomic_json(collected / "collection.json", receipt)
            with self.assertRaises(ValueError):
                setup_retry_charge(launch, "G1a")


if __name__ == "__main__":
    unittest.main()
