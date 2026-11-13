"""Fail closed on interrupted or mismatched W-PL all-train results."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from v23_asr_wpl_result import completed_selection, fixed_selection, inspect_training


class WPLResultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.plan = {"job": "fixture", "pilot": False, "revision": "original",
                     "source_sha256": {"trainer": "pin"}, "clips_sha256": "train-only",
                     "manifest_sha256": "manifest", "parent_resume_sha256": "parent"}
        self.selected = {"name": "W-PL", "epoch": 4, "revision": "original",
                         "repo": "fixture", "public_score": 47.54,
                         "adoption_threshold": 46.28, "public_sha256": "public-pin",
                         "sha256": "weights", "cer": 0.0552,
                         "licence": "bsd-3-clause", "release_date": "2023-12-19"}
        self.identity = {"candidate": "W-PL", "mode": "final", "fold": None,
                         "train_clips": 5036, "dev_clips": 534, "revision": "original",
                         "manifest_sha256": "train-only", "wpl_all_stage": "continuation",
                         "epochs": 4, "learning_rate": 1e-5, "batch_size": 1,
                         "effective_batch": 16, "world_size": 1,
                         "scheduler": "linear-10pct-warmup", "schedule_total_updates": 945}
        self.resume = {"identity": self.identity, "epoch": 3, "cursor": 160,
                       "step": 640, "files_sha256": {"model.safetensors": "model",
                                                        "train-state.pt": "state"}}
        self.stage = self.root / "wpl-continuation"
        self.write("wpl-provenance.json", self.plan)
        self.write("wpl-continuation/latest/resume.json", self.resume)
        self.write("wpl-continuation/budget-stop.json", {"epoch": 3})

    def write(self, name, value):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(value))

    def test_budget_stop_is_resumable_not_complete(self):
        result = inspect_training(self.root, self.plan)
        self.assertEqual(result["status"], "EXACT_RESUME_READY")
        self.assertEqual(result["checkpoint_path"], "wpl-continuation/latest")
        self.assertFalse(result["weights_downloaded"])

    def test_changed_inputs_schedule_or_missing_state_rejected(self):
        for key, bad in (("train_clips", 4502), ("revision", "other"),
                         ("schedule_total_updates", 1260), ("epochs", 6)):
            row = copy.deepcopy(self.resume)
            row["identity"][key] = bad
            self.write("wpl-continuation/latest/resume.json", row)
            with self.assertRaises(ValueError):
                inspect_training(self.root, self.plan)
        row = copy.deepcopy(self.resume)
        del row["files_sha256"]["train-state.pt"]
        self.write("wpl-continuation/latest/resume.json", row)
        with self.assertRaises(ValueError):
            inspect_training(self.root, self.plan)

    def test_incomplete_stop_cannot_be_exported(self):
        self.write("wpl-continuation/complete.json", {"epochs": 4})
        with self.assertRaises(ValueError):
            inspect_training(self.root, self.plan)
        with self.assertRaises(ValueError):
            fixed_selection({**self.selected, "public_score": 46.0})

    def test_finished_fourth_epoch_uses_existing_export_checks(self):
        self.resume.update(epoch=5, cursor=0, step=1260)
        self.write("wpl-continuation/latest/resume.json", self.resume)
        self.write("wpl-continuation/best/resume.json", self.resume)
        self.write("wpl-continuation/identity.json", self.identity)
        self.write("wpl-continuation/complete.json", {"epochs": 4, "smoke_passed": True})
        self.write("wpl-continuation/best.json", {**self.identity, "epoch": 4, "cer": 0.03})
        result = inspect_training(self.root, self.plan)
        self.assertEqual(result["status"], "TRAINING_COMPLETE")
        self.assertEqual(completed_selection(self.stage, self.selected, "train-only")["epochs"], 4)
        other = copy.deepcopy(self.resume)
        other["files_sha256"]["model.safetensors"] = "earlier-epoch"
        self.write("wpl-continuation/best/resume.json", other)
        with self.assertRaises(ValueError):
            completed_selection(self.stage, self.selected, "train-only")


if __name__ == "__main__":
    unittest.main()
