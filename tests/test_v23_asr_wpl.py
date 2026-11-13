"""W-PL pilot decisions and exact schedule transitions use real pinned receipts."""

import datetime
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from v22_asr_resume import digest
from v23_asr_wpl import parent, pilot_verdict, validate_stage


class WPLPilotTests(unittest.TestCase):
    def test_pilot_requires_all_signals(self):
        now = datetime.datetime.fromisoformat("2026-11-14T02:00:00+07:00")
        progress = [{"step": 100, "loss": 0.5, "elapsed": 2800}]
        smoke = {"clips": 20, "empty": 0}
        resume = {"step": 100, "skipped": 0}
        self.assertEqual(pilot_verdict(progress, smoke, resume, now=now)["value"], "pass")
        for bad_progress, bad_smoke, bad_resume in (
            ([{"loss": float("nan"), "elapsed": 2800}], smoke, resume),
            (progress, {"clips": 20, "empty": 1}, resume),
            (progress, {"clips": 8, "empty": 0}, resume),
            (progress, smoke, {"step": 1}),
            ([], smoke, resume),
        ):
            self.assertEqual(pilot_verdict(bad_progress, bad_smoke, bad_resume, now=now)["value"], "fail")

    def test_stage_schedule_and_corrupt_parent_rejected(self):
        args = SimpleNamespace(wpl_all_stage="initial", candidate="W-PL", mode="final",
                               batch_size=1, world_size=1, lr_multiplier=1.0,
                               save_resume=True, epochs=8, resume_checkpoint=None)
        validate_stage(args)
        args.epochs = 4
        with self.assertRaises(ValueError):
            validate_stage(args)
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint = Path(tmp) / "latest"
            checkpoint.mkdir()
            for name in ["model.safetensors", "train-state.pt"]:
                (checkpoint / name).write_text("fixture")
            identity = {"candidate": "W-PL", "mode": "final", "train_clips": 5036,
                        "manifest_sha256": "train-only", "revision": "original",
                        "batch_size": 1, "effective_batch": 16, "world_size": 1,
                        "learning_rate": 1e-5, "epochs": 8, "wpl_all_stage": "initial"}
            record = {"identity": identity, "epoch": 1, "cursor": 1600, "step": 100,
                      "files_sha256": {p.name: digest(p) for p in checkpoint.iterdir()}}
            receipt = checkpoint / "resume.json"
            receipt.write_text(json.dumps(record))
            self.assertEqual(parent(checkpoint, "train-only", "original", "initial")["resume_mode"], "exact")
            (Path(tmp) / "stage-complete.json").write_text(json.dumps({"epoch": 1, "smoke_passed": True}))
            with self.assertRaises(ValueError):
                parent(checkpoint, "train-only", "original", "continuation")
            record.update(epoch=2, cursor=0, step=315)
            receipt.write_text(json.dumps(record))
            result = parent(checkpoint, "train-only", "original", "continuation")
            self.assertEqual(result["resume_mode"], "wpl-epoch1-weights-fresh-optimizer")
            (checkpoint / "model.safetensors").write_text("corrupt")
            with self.assertRaises(ValueError):
                parent(checkpoint, "train-only", "original", "continuation")


if __name__ == "__main__":
    unittest.main()
