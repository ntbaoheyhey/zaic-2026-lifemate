import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from convert_finetuned_llm_mlx import verify_merged
from export_selected_llm_lora import (
    selected_checkpoint,
    verify_base,
    verify_selection_history,
)


class SelectedLLMTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        (self.bundle / "train.jsonl").write_text("synthetic train\n")
        self.manifest = {
            "files_sha256": {"train.jsonl": self.digest(self.bundle / "train.jsonl")}
        }
        self.write(self.bundle / "manifest.json", self.manifest)
        self.result = self.root / "result"
        self.result.mkdir()
        self.latest = self.result / "checkpoint-000100"
        self.best = self.result / "checkpoint-000050"
        self.provenance = {"bundle": self.manifest}
        self.progress = {
            "best_checkpoint": self.best.name,
            "best_loss": 0.5,
            "optimizer_updates": 100,
            "step": 100,
            "finished": False,
            "evaluation_history": [
                {"step": 50, "attempt": 50, "loss": 0.5},
                {"step": 100, "attempt": 100, "loss": 0.6},
            ],
        }
        for path, updates in ((self.latest, 100), (self.best, 50)):
            path.mkdir()
            self.write(
                path / "progress.json",
                {
                    "provenance": self.provenance,
                    "progress": {
                        **self.progress,
                        "optimizer_updates": updates,
                        "step": updates,
                        "evaluation_history": [
                            event
                            for event in self.progress["evaluation_history"]
                            if event["step"] <= updates
                        ],
                    },
                },
            )
            for name in (
                "adapter_model.safetensors",
                "adapter_config.json",
                "training.pt",
            ):
                (path / name).write_bytes(b"synthetic checkpoint")
        self.run = {
            "checkpoint": self.latest.name,
            "provenance": self.provenance,
            "progress": self.progress,
        }
        self.write(self.result / "run.json", self.run)

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value))

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_selects_best_not_latest_even_before_epoch_finishes(self):
        _, checkpoint, hashes = selected_checkpoint(self.result, self.bundle)
        self.assertEqual(checkpoint, self.best)
        self.assertEqual(len(hashes), 4)

    def test_changed_bundle_or_best_selection_rejected(self):
        self.write(
            self.result / "run.json",
            {**self.run, "progress": {**self.progress, "best_loss": 0.6}},
        )
        with self.assertRaisesRegex(ValueError, "Recorded selected"):
            selected_checkpoint(self.result, self.bundle)
        self.write(self.result / "run.json", self.run)
        (self.bundle / "train.jsonl").write_text("changed\n")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            selected_checkpoint(self.result, self.bundle)

    def test_smoke_without_heldout_selection_cannot_be_exported(self):
        self.write(
            self.latest / "progress.json",
            {
                "provenance": self.provenance,
                "progress": {
                    **self.progress,
                    "best_checkpoint": None,
                    "best_loss": None,
                },
            },
        )
        with self.assertRaisesRegex(ValueError, "smoke is insufficient"):
            selected_checkpoint(self.result, self.bundle)

    def test_selected_checkpoint_must_be_true_heldout_minimum(self):
        for loss in (0.4, 0.5):
            progress = {
                **self.progress,
                "evaluation_history": [
                    {"step": 50, "attempt": 50, "loss": loss},
                    {"step": 100, "attempt": 100, "loss": 0.5},
                ],
                "best_checkpoint": self.latest.name,
            }
            with self.assertRaisesRegex(ValueError, "earliest heldout minimum"):
                verify_selection_history(progress)

    def test_skipped_optimizer_attempts_bind_to_saved_attempt(self):
        progress = {
            **self.progress,
            "step": 103,
            "best_checkpoint": "checkpoint-000052",
            "evaluation_history": [
                {"step": 50, "attempt": 52, "loss": 0.5},
                {"step": 100, "attempt": 103, "loss": 0.6},
            ],
        }
        self.assertEqual(verify_selection_history(progress)["attempt"], 52)

    def test_invalid_loss_or_nonmonotonic_history_rejected(self):
        for events in (
            [],
            [{"step": 50, "attempt": 50, "loss": float("nan")}],
            [{"step": 50, "attempt": 49, "loss": 0.5}],
            [{"step": 101, "attempt": 101, "loss": 0.5}],
            [{"step": 50, "attempt": 50, "loss": True}],
            [self.progress["evaluation_history"][0]] * 2,
        ):
            with self.assertRaisesRegex(ValueError, "heldout evaluation history"):
                verify_selection_history(
                    {**self.progress, "evaluation_history": events}
                )

    def test_base_must_match_allowlist_and_every_training_model_file(self):
        base = self.root / "base"
        base.mkdir()
        allowed = {"base_model": "synthetic/model", "base_revision": "a" * 40}
        pin = {"repo_id": allowed["base_model"], "revision": allowed["base_revision"]}
        self.write(base / "download-manifest.json", pin)
        self.write(base / "config.json", {"model_type": "qwen3_5"})
        (base / "model.safetensors").write_bytes(b"synthetic tensor file")
        record = {
            "provenance": {
                "config": {"model": pin},
                "model_files": {p.name: self.digest(p) for p in base.iterdir()},
            }
        }
        self.assertEqual(verify_base(base, record, allowed), pin)
        with self.assertRaisesRegex(ValueError, "Base revision"):
            verify_base(base, record, {**allowed, "base_revision": "b" * 40})
        (base / "model.safetensors").write_bytes(b"changed tensors")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            verify_base(base, record, allowed)

    def test_mlx_conversion_rejects_changed_or_unverified_export(self):
        source = self.root / "merged"
        source.mkdir()
        (source / "model.safetensors").write_bytes(b"synthetic tensor file")
        allowed = {"base_model": "synthetic/model", "base_revision": "a" * 40}
        record = {
            "status": "export-complete",
            "merged_layers_verified": 2,
            **allowed,
            "files_sha256": {
                "model.safetensors": self.digest(source / "model.safetensors")
            },
        }
        self.write(source / "run.json", record)
        self.write(source / "download-manifest.json", {"conversion": record})
        self.assertEqual(verify_merged(source, allowed)[1], record)
        (source / "model.safetensors").write_bytes(b"changed tensors")
        with self.assertRaisesRegex(ValueError, "export hashes"):
            verify_merged(source, allowed)
