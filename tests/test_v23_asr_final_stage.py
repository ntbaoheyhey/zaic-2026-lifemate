"""Reject held-out/partial parents and corrupted weights for all-train stage two."""

import json
import math
import tempfile
import unittest
from pathlib import Path

from v22_asr_followup import (
    commands,
    final_commands,
    final_continuation_command,
    validate,
)
from v22_asr_resume import digest, read_final_stage
from v22_asr_train import evaluation_epoch


class FinalStageTests(unittest.TestCase):
    def test_two_distinct_schedules_and_inference_only_public_sanity(self):
        for epoch in (4, 6):
            recipe = {
                "candidate": "W-PM",
                "epochs": epoch,
                "public_selected_epoch": epoch,
                "revision": "original",
                "promoted": True,
                "decision_sha256": "public-selection",
                "v23_all_train": True,
            }
            validate(recipe, "final", 21600)
            stages = commands("root", recipe, "final", "out", 21600)
            self.assertEqual(len(stages), 1)
            _, initial, env = stages[0]
            self.assertEqual(initial[initial.index("--epochs") + 1], "4")
            self.assertNotIn("--resume-checkpoint", initial)
            self.assertNotIn("--lr-multiplier", initial)
            self.assertIn("--save-resume", initial)
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "0")
            export, sanity = final_commands(
                "root", "out", recipe, "public-sanity", "pin"
            )
            self.assertNotIn("public-sanity", " ".join(initial + export))
            self.assertIn("public-sanity", sanity)
            self.assertIn("out/final-six" if epoch == 6 else "out/final", export)
            if epoch == 6:
                continuation, env = final_continuation_command(
                    "root", "out", recipe, 9000
                )
                self.assertIn("--final-stage-continuation", continuation)
                self.assertIn("out/final/latest", continuation)
                self.assertEqual(
                    continuation[continuation.index("--lr-multiplier") + 1], "0.5"
                )
                self.assertEqual(continuation[continuation.index("--epochs") + 1], "6")
                self.assertNotIn("public-sanity", " ".join(continuation))
            else:
                with self.assertRaises(ValueError):
                    final_continuation_command("root", "out", recipe, 9000)
        for changes in (
            {"public_selected_epoch": 4},
            {"world_size": 2},
            {"batch_size": 8},
            {"candidate": "W-PL"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate({**recipe, **changes}, "final", 21600)

    def parent(self, root):
        checkpoint = root / "stage4" / "latest"
        checkpoint.mkdir(parents=True)
        for name in ("model.safetensors", "train-state.pt", "config.json"):
            (checkpoint / name).write_text("fixture " + name)
        identity = {
            "candidate": "W-PM",
            "mode": "final",
            "revision": "original",
            "manifest_sha256": "train-only",
            "train_clips": 5036,
            "dev_clips": 534,
            "epochs": 4,
            "effective_batch": 16,
            "learning_rate": 2e-5,
            "world_size": 1,
            "resume_mode": None,
        }
        record = {
            "identity": identity,
            "epoch": 5,
            "cursor": 0,
            "step": 1260,
            "best_cer": 0.02,
            "skipped": 0,
            "files_sha256": {p.name: digest(p) for p in checkpoint.iterdir()},
        }
        (checkpoint / "resume.json").write_text(json.dumps(record))
        (checkpoint.parent / "complete.json").write_text(
            json.dumps(
                {
                    "epochs": 4,
                    "smoke_passed": True,
                }
            )
        )
        return checkpoint, record

    def test_fresh_schedule_starts_at_five_and_keeps_fixed_final_epoch(self):
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint, _ = self.parent(Path(tmp))
            result = read_final_stage(checkpoint, "train-only", "original")
            self.assertEqual(
                (result["epoch"], result["cursor"], result["step"]), (5, 0, 1260)
            )
            self.assertEqual(
                result["resume_mode"], "final-epoch4-weights-fresh-optimizer"
            )
            self.assertTrue(math.isinf(result["best_cer"]))
            self.assertFalse(evaluation_epoch("final", 5, 6))
            self.assertTrue(evaluation_epoch("final", 6, 6))

    def test_rejects_wrong_scope_recipe_partial_fit_and_changed_state(self):
        mutations = [
            ("identity", "mode", "screen"),
            ("identity", "train_clips", 4502),
            ("identity", "revision", "other"),
            ("identity", "epochs", 6),
            ("identity", "manifest_sha256", "other"),
            ("identity", "learning_rate", 1e-5),
            ("identity", "world_size", 2),
            (None, "epoch", 4),
            (None, "cursor", 16),
        ]
        for section, key, value in mutations:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                checkpoint, record = self.parent(Path(tmp))
                (record[section] if section else record)[key] = value
                (checkpoint / "resume.json").write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    read_final_stage(checkpoint, "train-only", "original")
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint, _ = self.parent(Path(tmp))
            (checkpoint / "model.safetensors").write_text("changed")
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                read_final_stage(checkpoint, "train-only", "original")
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint, _ = self.parent(Path(tmp))
            (checkpoint.parent / "complete.json").write_text('{"epochs": 3}')
            with self.assertRaisesRegex(ValueError, "did not complete"):
                read_final_stage(checkpoint, "train-only", "original")


if __name__ == "__main__":
    unittest.main()
