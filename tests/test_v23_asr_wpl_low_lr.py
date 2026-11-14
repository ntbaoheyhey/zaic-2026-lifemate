"""Reject changed continuation recipes and evaluate pilot signals together."""

import datetime
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from v22_asr_resume import digest
from v23_asr_wpl import parent, validate_stage
from v23_asr_wpl_low_lr import verdict


class LowLRTests(unittest.TestCase):
    def test_only_registered_recipe_is_accepted(self):
        args = {"wpl_all_stage": "low_lr", "candidate": "W-PL", "mode": "final",
                "batch_size": 1, "world_size": 1, "lr_multiplier": 0.5, "save_resume": True,
                "epochs": 6, "resume_checkpoint": "parent"}
        validate_stage(SimpleNamespace(**args))
        for key, bad in [("lr_multiplier", 1), ("epochs", 4), ("batch_size", 2),
                         ("resume_checkpoint", None), ("mode", "screen")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_stage(SimpleNamespace(**{**args, key: bad}))

    def test_fresh_optimizer_boundary_and_exact_pilot_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkpoint = root / "latest"
            checkpoint.mkdir()
            for name in ["model.safetensors", "train-state.pt"]:
                (checkpoint / name).write_bytes(b"fixture")
            identity = {"candidate": "W-PL", "mode": "final", "train_clips": 5036,
                        "manifest_sha256": "train", "revision": "pinned",
                        "batch_size": 1, "effective_batch": 16, "world_size": 1,
                        "learning_rate": 1e-5, "epochs": 4, "wpl_all_stage": "continuation"}
            record = {"identity": identity, "epoch": 5, "cursor": 0, "step": 1260,
                      "files_sha256": {p.name: digest(p) for p in checkpoint.iterdir()}}
            receipt = checkpoint / "resume.json"
            receipt.write_text(json.dumps(record))
            complete = root / "complete.json"
            complete.write_text(json.dumps({"epochs": 4, "smoke_passed": True}))
            result = parent(checkpoint, "train", "pinned", "low_lr")
            self.assertEqual(result["resume_mode"], "wpl-epoch4-weights-fresh-optimizer")
            self.assertEqual(result["parent_resume_sha256"], digest(receipt))
            record["cursor"] = 16
            receipt.write_text(json.dumps(record))
            with self.assertRaises(ValueError):
                parent(checkpoint, "train", "pinned", "low_lr")
            identity.update(wpl_all_stage="low_lr", learning_rate=5e-6, epochs=6)
            record.update(cursor=1600, step=1360)
            receipt.write_text(json.dumps(record))
            complete.unlink()
            self.assertEqual(parent(checkpoint, "train", "pinned", "low_lr")["resume_mode"], "exact")
            for key, bad in [("learning_rate", 1e-5), ("epochs", 7)]:
                receipt.write_text(json.dumps({**record, "identity": {**identity, key: bad}}))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    parent(checkpoint, "train", "pinned", "low_lr")
            receipt.write_text(json.dumps(record))
            (checkpoint / "model.safetensors").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                parent(checkpoint, "train", "pinned", "low_lr")

    def test_pilot_cannot_pass_only_from_seen_dev_cer(self):
        now = datetime.datetime.fromisoformat("2026-11-14T12:00:00+07:00")
        progress = [{"loss": .02, "elapsed": 2000}]
        smoke = {"passed": True, "clips": 20, "empty": 0}
        metric = {"clips": 534, "cer": .005, "empty": 0}
        resume = {"step": 1360, "skipped": 0}
        plan = {"parent_step": 1260, "parent_skipped": 0, "cer_limit": .06018808777429467,
                "eta_deadline": "2026-11-15T12:00:00+07:00"}
        self.assertEqual(verdict(progress, smoke, metric, resume, plan, now)["value"], "pass")
        cases = [(progress, smoke, {**metric, "empty": 1}, resume),
                 (progress, smoke, {**metric, "cer": float("nan")}, resume),
                 (progress, smoke, {**metric, "cer": plan["cer_limit"]}, resume),
                 (progress, {**smoke, "empty": 1}, metric, resume),
                 (progress, smoke, metric, {**resume, "skipped": 1}),
                 (progress, smoke, metric, {**resume, "step": 1260}),
                 ([{"loss": float("nan"), "elapsed": 2000}], smoke, metric, resume),
                 ([{"loss": .02, "elapsed": 1e6}], smoke, metric, resume)]
        for inputs in cases:
            with self.subTest(inputs=inputs):
                self.assertEqual(verdict(*inputs, plan, now)["value"], "fail")


if __name__ == "__main__":
    unittest.main()
