"""Keep OOM recovery distinct from a failed checkpoint or nonfinite training."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v26a_training_worker as worker_tests
from v26a_training_plan import oom_retry_charge, sha
from v26a_training_worker import training_environment, validate

from lifemate.run_io import atomic_json


class OOMRetryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.launch = self.root / "launch"
        self.collected = self.root / "collected"
        self.plan = worker_tests.G1TrainingContractTest().plan()
        self.plan.update(job="v26a-oom-fixture", init_spec={"parent": "fixed"})
        self.plan["config"]["charged_seconds"] = 60.0
        atomic_json(self.launch / "plan.local.json", self.plan)
        atomic_json(
            self.collected / "wall-result.json",
            {"exit_code": 1, "elapsed_seconds": 531.0},
        )
        atomic_json(
            self.collected / "fit/input-provenance.json",
            {"job": self.plan["job"], "file_pins": self.plan["pins"]},
        )
        (self.collected / "fit/training.log").write_text(
            "torch.OutOfMemoryError: CUDA out of memory\n"
        )
        self.progress = {
            "sources_seen": 12,
            "cursor": 12,
            "epoch": 0,
            "losses": [0.2],
            "grad_norm": 0.4,
            "lr": 1.25e-5,
            "skipped": False,
        }
        self.write_progress(self.progress)
        self.seal()

    def write_progress(self, row):
        (self.collected / "fit/training-from-00000000.jsonl").write_text(
            json.dumps(row) + "\n"
        )

    def seal(self):
        atomic_json(
            self.collected / "collection.json",
            {
                "job": self.plan["job"],
                "remote_status": "ERROR",
                "files_sha256": {
                    str(p.relative_to(self.collected)): sha(p)
                    for p in self.collected.rglob("*")
                    if p.is_file() and p.name != "collection.json"
                },
            },
        )

    def test_failed_time_is_added_and_restart_binds_the_original_parent(self):
        retry = oom_retry_charge(self.launch, "G1a")
        self.assertEqual(retry["charged_seconds"], 591.0)
        self.assertEqual(retry["trained_sources"], 12)
        fresh = copy.deepcopy(self.plan)
        fresh["config"]["charged_seconds"] = retry["charged_seconds"]
        fresh["oom_retry"] = retry
        validate(fresh)
        for changed in (
            {"training_sha256": "other"},
            {"init_spec": {}},
            {"trained_sources": 360},
            {"restart_from_original_parent": False},
        ):
            bad = copy.deepcopy(fresh)
            bad["oom_retry"].update(changed)
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                validate(bad)
        fresh["config"]["charged_seconds"] = 0
        with self.assertRaises(ValueError):
            validate(fresh)

    def test_nonfinite_skipped_and_checkpoint_complete_progress_cannot_retry(self):
        for changed in (
            {"losses": [float("nan")]},
            {"grad_norm": float("inf")},
            {"skipped": True},
            {"sources_seen": 360, "cursor": 360},
            {"epoch": 1},
            {"cursor": 8},
        ):
            self.write_progress(self.progress | changed)
            self.seal()
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                oom_retry_charge(self.launch, "G1a")

    def test_saved_checkpoint_or_another_error_must_not_cold_restart(self):
        for name in (
            "fit/checkpoints/c00000360/training.json",
            "fit/latest.json",
            "g1-spec.json",
            "fit/training-finished.json",
            "p0/A152.run.json",
        ):
            path = self.collected / name
            atomic_json(path, {})
            self.seal()
            with self.subTest(name=name), self.assertRaises(ValueError):
                oom_retry_charge(self.launch, "G1a")
            path.unlink()
        (self.collected / "fit/training.log").write_text("ImportError: fixture\n")
        self.seal()
        with self.assertRaises(ValueError):
            oom_retry_charge(self.launch, "G1a")

    def test_evidence_tampering_and_negative_elapsed_time_fail_closed(self):
        self.write_progress(self.progress | {"cursor": 4})
        with self.assertRaisesRegex(ValueError, "evidence changed"):
            oom_retry_charge(self.launch, "G1a")
        self.write_progress(self.progress)
        atomic_json(
            self.collected / "wall-result.json",
            {"exit_code": 1, "elapsed_seconds": -1},
        )
        self.seal()
        with self.assertRaises(ValueError):
            oom_retry_charge(self.launch, "G1a")

    def test_child_process_restores_parent_allocator_before_torch_import(self):
        with patch.dict(os.environ, {"PYTORCH_CUDA_ALLOC_CONF": "conflicting"}):
            env = training_environment(Path("fixture-stage"))
        self.assertEqual(env["PYTORCH_CUDA_ALLOC_CONF"], "expandable_segments:True")
        self.assertEqual(env["HF_HUB_OFFLINE"], "1")
        self.assertEqual(env["TRANSFORMERS_OFFLINE"], "1")
        self.assertIn("fixture-stage/scripts", env["PYTHONPATH"])


if __name__ == "__main__":
    unittest.main()
