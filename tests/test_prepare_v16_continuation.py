import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_v16_continuation import require_boundary


class ContinuationGateTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "id": "B1",
            "expected_pairs": 2850,
            "accumulation": 8,
            "epochs": 2,
        }
        provenance = {"bundle_sha256": "a" * 64, "config": self.config}
        self.record = {
            "status": "epoch-complete",
            "progress": {
                "epoch": 1,
                "cursor": 0,
                "optimizer_updates": 357,
                "attempts": 360,
            },
            "provenance": provenance,
        }
        self.checkpoint = {
            k: copy.deepcopy(self.record[k]) for k in ("progress", "provenance")
        }
        self.checkpoint["files_sha256"] = {
            key: "b" * 64
            for key in (
                "adapter_config.json",
                "adapter_model.safetensors",
                "training.pt",
            )
        }
        self.gate = {
            "bundle_sha256": "a" * 64,
            "train_id": "B1",
            "epoch": 1,
            "panel": "T100",
            "score": 50.25,
            "prediction_sha256": "c" * 64,
            "epoch_checkpoint_sha256": "d" * 64,
        }

    def check(self, target=2):
        require_boundary(
            self.record, self.checkpoint, self.config, "a" * 64, target, self.gate
        )

    def test_epoch_two_requires_strict_t100_floor_and_matching_arm(self):
        self.check()
        for change in (
            {"score": 50.24},
            {"score": float("nan")},
            {"panel": "H150"},
            {"train_id": "B2"},
            {"bundle_sha256": "b" * 64},
        ):
            with self.subTest(change=change):
                saved = self.gate
                self.gate = {**saved, **change}
                with self.assertRaises(ValueError):
                    self.check()
                self.gate = saved

    def test_missing_gate_or_incomplete_epoch_one_refuses_epoch_two(self):
        saved = self.gate
        self.gate = None
        with self.assertRaises(ValueError):
            self.check()
        self.gate = saved
        progress = {
            "epoch": 0,
            "cursor": 1160,
            "optimizer_updates": 145,
            "attempts": 148,
        }
        self.record.update(status="time-boundary", progress=progress)
        self.checkpoint["progress"] = dict(progress)
        with self.assertRaises(ValueError):
            self.check()
        self.gate = None
        self.check(target=1)

    def test_time_boundary_inside_epoch_two_preserves_the_same_gate(self):
        progress = {"epoch": 1, "cursor": 80, "optimizer_updates": 367, "attempts": 370}
        self.record.update(status="time-boundary", progress=progress)
        self.checkpoint["progress"] = dict(progress)
        self.check()

    def test_changed_progress_recipe_or_missing_checkpoint_refuses_resume(self):
        for kind in ("progress", "recipe", "files"):
            with self.subTest(kind=kind):
                original = copy.deepcopy(self.checkpoint)
                if kind == "progress":
                    self.checkpoint["progress"]["attempts"] += 1
                elif kind == "recipe":
                    self.checkpoint["provenance"]["config"]["accumulation"] = 4
                else:
                    del self.checkpoint["files_sha256"]["training.pt"]
                with self.assertRaises(ValueError):
                    self.check()
                self.checkpoint = original

    def test_completed_epoch_is_not_replayed(self):
        self.gate = None
        with self.assertRaises(ValueError):
            self.check(target=1)
