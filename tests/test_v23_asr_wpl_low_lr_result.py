"""Reject stale completion markers and changed low-LR training provenance."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_asr_resume import digest
from v23_asr_wpl_low_lr_result import inspect_training
from v24_asr_low_lr_export import completed_selection


class LowLRResultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.plan = {"job": "fixture", "pilot": True, "revision": "original",
                     "source_sha256": {"trainer": "pin"}, "clips_sha256": "train-only",
                     "manifest_sha256": "manifest", "parent_resume_sha256": "parent",
                     "parent_step": 1260, "parent_skipped": 0, "target_epoch": 6,
                     "learning_rate": 5e-6, "public_audio_training": False}
        self.provenance = {**self.plan, "input_receipts": {
            split: {"split": split, "verified_audio_clips": count,
                    "manifest_sha256": "train-only"}
            for split, count in (("ASR_TRAIN", 4502), ("ASR_DEV", 534))}}
        self.identity = {"candidate": "W-PL", "mode": "final", "fold": None,
                         "revision": "original", "train_clips": 5036, "dev_clips": 534,
                         "manifest_sha256": "train-only", "wpl_all_stage": "low_lr",
                         "epochs": 6, "learning_rate": 5e-6, "batch_size": 1,
                         "effective_batch": 16, "world_size": 1,
                         "optimizer": "Adafactor fixed LR; factored states fit full FP32 parameters on T4",
                         "scheduler": "linear-10pct-warmup", "schedule_total_updates": 630,
                         "resume_mode": "wpl-epoch4-weights-fresh-optimizer"}
        self.resume = {"format": "v22-asr-exact-resume", "identity": self.identity,
                       "epoch": 5, "cursor": 1600, "step": 1360, "skipped": 0,
                       "files_sha256": {"train-state.pt": "a" * 64,
                                        "model.safetensors": "b" * 64}}
        self.write("provenance.json", self.provenance)
        self.write("wpl-low-lr/identity.json", self.identity)
        self.write_resume(self.resume)
        self.write("wpl-low-lr/budget-stop.json", {"epoch": 5, "step": 1360})

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def write_resume(self, resume):
        self.write("wpl-low-lr/latest/resume.json", resume)
        self.write("pilot-verdict.json", {"resume_sha256": digest(
            self.root / "wpl-low-lr/latest/resume.json")})

    def test_budget_stop_is_resumable_and_has_all_input_receipts(self):
        record = inspect_training(self.root, self.plan)
        self.assertEqual(record["status"], "EXACT_RESUME_READY")
        self.assertEqual(record["training_inputs_verified"], 5036)
        self.assertIn("train-state.pt", record["checkpoint_sha256"])
        self.assertFalse(record["weights_downloaded"])

    def test_unverified_or_changed_training_input_is_rejected(self):
        for split in ("ASR_TRAIN", "ASR_DEV"):
            bad = copy.deepcopy(self.provenance)
            bad["input_receipts"][split]["verified_audio_clips"] -= 1
            self.write("provenance.json", bad)
            with self.subTest(split=split), self.assertRaises(ValueError):
                inspect_training(self.root, self.plan)
        self.write("provenance.json", {**self.provenance, "clips_sha256": "other"})
        with self.assertRaises(ValueError):
            inspect_training(self.root, self.plan)

    def test_incomplete_checkpoint_rejects_stale_completion_marker(self):
        self.write("wpl-low-lr/complete.json", {"epochs": 6, "smoke_passed": True})
        with self.assertRaisesRegex(ValueError, "sixth epoch"):
            inspect_training(self.root, self.plan)

    def test_missing_optimizer_or_inconsistent_cursor_is_rejected(self):
        variants = []
        no_state = copy.deepcopy(self.resume)
        del no_state["files_sha256"]["train-state.pt"]
        variants.append(no_state)
        variants.extend([{**self.resume, "cursor": 1601}, {**self.resume, "step": 1361}])
        for resume in variants:
            self.write_resume(resume)
            with self.subTest(resume=resume), self.assertRaises(ValueError):
                inspect_training(self.root, self.plan)

    def test_finished_continuation_requires_exact_state_and_result_binding(self):
        self.plan["pilot"] = False
        self.provenance["pilot"] = False
        self.identity["resume_mode"] = "exact"
        self.resume.update(epoch=7, cursor=0, step=1890)
        self.write("provenance.json", self.provenance)
        self.write("wpl-low-lr/identity.json", self.identity)
        self.write_resume(self.resume)
        self.write("wpl-low-lr/complete.json", {"epochs": 6, "smoke_passed": True})
        result = {"completed": True, "epoch": 7, "step": 1890,
                  "resume_sha256": digest(self.root / "wpl-low-lr/latest/resume.json")}
        self.write("result.json", result)
        self.assertEqual(inspect_training(self.root, self.plan)["status"], "TRAINING_COMPLETE")
        self.write("result.json", {**result, "resume_sha256": "other-checkpoint"})
        with self.assertRaisesRegex(ValueError, "different checkpoint"):
            inspect_training(self.root, self.plan)

    def test_export_rejects_earlier_best_even_after_training_completes(self):
        self.plan.update(pilot=False, cer_limit=0.06018808777429467)
        self.provenance["pilot"] = False
        self.identity["resume_mode"] = "exact"
        self.resume.update(epoch=7, cursor=0, step=1890)
        self.write("provenance.json", self.provenance)
        self.write("wpl-low-lr/identity.json", self.identity)
        self.write_resume(self.resume)
        self.write("wpl-low-lr/best/resume.json", self.resume)
        self.write("wpl-low-lr/complete.json", {"epochs": 6, "smoke_passed": True})
        self.write("wpl-low-lr/best.json", {**self.identity, "epoch": 6, "cer": 0.007})
        self.write("result.json", {"completed": True, "epoch": 7, "step": 1890,
                                  "resume_sha256": digest(self.root / "wpl-low-lr/latest/resume.json")})
        pilot = {"value": "pass", "target_epoch": 6, "public_audio_used_for_training": False,
                 "exact_resume_saved": True}
        eligibility = {"repo": "fixture", "revision": "original", "licence": "bsd-3-clause",
                       "release_date": "2023-12-19"}
        selection = completed_selection(self.root, self.plan, pilot, eligibility)
        self.assertEqual(selection["epochs"], 6)
        self.assertIn("public adoption pending", selection["promotion_scope"])
        earlier = copy.deepcopy(self.resume)
        earlier["files_sha256"]["model.safetensors"] = "c" * 64
        self.write("wpl-low-lr/best/resume.json", earlier)
        with self.assertRaisesRegex(ValueError, "sixth-epoch tensors"):
            completed_selection(self.root, self.plan, pilot, eligibility)


if __name__ == "__main__":
    unittest.main()
