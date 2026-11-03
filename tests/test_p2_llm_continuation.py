import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_kaggle_preflight

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_preflight import preflight
from prepare_p2_llm_continuation import (
    checkpoint_setup,
    prepare,
    verified_best,
    verified_checkpoint,
)


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.result, self.dataset = self.root / "result", self.root / "dataset"
        self.checkpoint = self.result / "checkpoint-000106"
        self.checkpoint.mkdir(parents=True)
        self.dataset.mkdir()
        self.data = self.dataset / "train.jsonl"
        self.data.write_text("synthetic data\n")
        self.manifest = {
            "files_sha256": {
                self.data.name: hashlib.sha256(self.data.read_bytes()).hexdigest()
            }
        }
        self.write(self.dataset / "manifest.json", self.manifest)
        self.progress = {
            "step": 106,
            "optimizer_updates": 105,
            "cursor": 840,
            "finished": False,
            "best_loss": None,
        }
        self.provenance = {"bundle": self.manifest, "config": {"seed": 2026}}
        self.run = {
            "checkpoint": self.checkpoint.name,
            "provenance": self.provenance,
            "progress": {**self.progress, "optimizer_updates": 107, "cursor": 856},
        }
        self.write(self.result / "run.json", self.run)
        self.save_checkpoint(self.checkpoint, self.progress)

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data))

    def save_checkpoint(self, checkpoint, progress):
        checkpoint.mkdir(exist_ok=True)
        self.write(
            checkpoint / "progress.json",
            {"progress": progress, "provenance": self.provenance},
        )
        for name in ("adapter_model.safetensors", "adapter_config.json", "training.pt"):
            (checkpoint / name).write_bytes(b"synthetic checkpoint")

    def test_interrupted_run_resumes_last_saved_boundary_without_summary(self):
        selected, hashes = verified_checkpoint(self.result, self.dataset)
        self.assertEqual(selected, self.checkpoint.resolve())
        self.assertEqual(len(hashes), 4)
        self.assertFalse((self.result / "summary.json").exists())

    def test_changed_bundle_or_incomplete_checkpoint_rejected(self):
        self.data.write_text("changed data\n")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            verified_checkpoint(self.result, self.dataset)
        self.data.write_text("synthetic data\n")
        (self.checkpoint / "adapter_config.json").unlink()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            verified_checkpoint(self.result, self.dataset)

    def test_untrained_finished_and_conflicting_provenance_rejected(self):
        for change in ({"optimizer_updates": 0}, {"finished": True}):
            self.save_checkpoint(self.checkpoint, {**self.progress, **change})
            with self.assertRaisesRegex(ValueError, "successful boundary"):
                verified_checkpoint(self.result, self.dataset)
        self.save_checkpoint(self.checkpoint, self.progress)
        for change in (
            {"provenance": {}},
            {"progress": {**self.progress, "cursor": 832}},
            {"progress": {**self.progress, "finished": True}},
            {"checkpoint": "../outside"},
        ):
            with self.subTest(change=change):
                self.write(self.result / "run.json", {**self.run, **change})
                with self.assertRaises(ValueError):
                    verified_checkpoint(self.result, self.dataset)

    def test_best_selection_survives_later_nonimproving_updates(self):
        best = self.result / "checkpoint-000051"
        selected = {
            **self.progress,
            "best_loss": 0.5,
            "best_checkpoint": best.name,
        }
        self.save_checkpoint(self.checkpoint, selected)
        self.save_checkpoint(best, {**selected, "optimizer_updates": 50, "cursor": 400})
        name, hashes = verified_best(self.result, self.checkpoint)
        self.assertEqual(name, best.name)
        self.assertEqual(len(hashes), 4)
        self.save_checkpoint(best, {**selected, "best_loss": 0.6})
        with self.assertRaisesRegex(ValueError, "Selected best checkpoint differs"):
            verified_best(self.result, self.checkpoint)

    def test_pre_eval_resume_needs_no_best_but_missing_best_is_rejected(self):
        self.assertEqual(verified_best(self.result, self.checkpoint), (None, None))
        self.save_checkpoint(self.checkpoint, {**self.progress, "best_loss": 0.5})
        with self.assertRaisesRegex(ValueError, "without a selected"):
            verified_best(self.result, self.checkpoint)

    def test_portable_checkpoint_is_checked_in_all_four_mount_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset, notebook = test_kaggle_preflight.KagglePreflightTests().fixture(
                root
            )
            portable = root / "portable"
            portable.mkdir()
            dataset.rename(portable / "training")
            checkpoint = portable / "checkpoints/boundary"
            checkpoint.mkdir(parents=True)
            self.save_checkpoint(checkpoint, self.progress)
            hashes = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in checkpoint.iterdir()
            }
            document = json.loads(notebook.read_text())
            document["cells"][0]["source"] += checkpoint_setup(hashes, None).splitlines(
                keepends=True
            )
            self.write(notebook, document)
            self.assertEqual(len(preflight(notebook, portable)["layouts"]), 4)
            (checkpoint / "training.pt").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "corrupted"):
                preflight(notebook, portable)

    def test_checkpoint_locator_accepts_extracted_archive_and_rejects_corruption(self):
        _, hashes = verified_checkpoint(self.result, self.dataset)
        scope = {"INPUT": self.root / "absent-input", "TEMP": self.root}
        source = checkpoint_setup(hashes, None)
        exec(source, scope)  # noqa: S102
        self.assertEqual(scope["RESUME"], self.checkpoint.resolve())
        self.assertIsNone(scope["BEST_SOURCE"])
        (self.checkpoint / "training.pt").write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "missing or corrupted"):
            exec(source, scope)  # noqa: S102

    def test_generated_continuation_copies_best_and_uses_session_budget(self):
        best = self.result / "checkpoint-000051"
        selected = {**self.progress, "best_loss": 0.5, "best_checkpoint": best.name}
        self.save_checkpoint(self.checkpoint, selected)
        self.save_checkpoint(best, {**selected, "optimizer_updates": 50, "cursor": 400})
        prior = self.root / "outputs/kaggle/prior"
        prior.mkdir(parents=True)
        (prior / "results").mkdir()
        self.result.rename(prior / "results/lora-epoch")
        self.dataset.rename(prior / "dataset")
        (prior / "kernel").mkdir()
        self.write(
            prior / "kernel/notebook.ipynb",
            {
                "cells": [
                    {
                        "source": [
                            "started = 0\n"
                            + checkpoint_setup({"obsolete": "old-hash"}, None)
                        ],
                        "outputs": [],
                    },
                    {
                        "source": ["remaining = 4200 - (time.monotonic() - started)\n"],
                        "outputs": [],
                    },
                ]
            },
        )
        self.write(
            prior / "kernel/kernel-metadata.json",
            {"id": "synthetic-owner/prior", "is_private": True},
        )
        previous_cwd = Path.cwd()
        try:
            os.chdir(self.root)
            with patch("builtins.print"):
                prepare("next", "prior", "lora-epoch", 36000)
            notebook = json.loads(Path("kaggle/jobs/next/notebook.ipynb").read_text())
            self.assertIn("36000 -", "".join(notebook["cells"][1]["source"]))
            self.assertNotIn("old-hash", "".join(notebook["cells"][0]["source"]))
            metadata = json.loads(
                Path("kaggle/jobs/next/kernel-metadata.json").read_text()
            )
            self.assertEqual(metadata["kernel_sources"], [])
            self.assertEqual(
                metadata["dataset_sources"], ["<KAGGLE_OWNER>/lifemate-next"]
            )
            self.assertEqual(
                (Path("outputs/kaggle/next/dataset/train.jsonl")).read_bytes(),
                (prior / "dataset/train.jsonl").read_bytes(),
            )
            portable = Path("outputs/kaggle/next/portable/checkpoints")
            self.assertTrue((portable / best.name / "training.pt").is_file())
            self.assertTrue((portable / self.checkpoint.name / "training.pt").is_file())
            stage = "".join(notebook["cells"][-1]["source"])
            compile(stage, "continuation", "exec")
            # Execute staging with a fake trainer to inspect the actual files passed.
            scope = {
                "INPUT": prior,
                "WORK": self.root / "working",
                "BUNDLE": prior / "dataset",
                "MODEL": self.root / "model",
                "os": os,
                "sys": sys,
                "RESUME": prior / "results/lora-epoch" / self.checkpoint.name,
                "BEST_SOURCE": prior / "results/lora-epoch" / best.name,
            }

            class StopBeforeTraining(Exception):
                pass

            def fake_training(command, **kwargs):
                staged = kwargs["output"] / best.name
                self.assertTrue((staged / "adapter_model.safetensors").is_file())
                self.assertEqual(
                    command[-1],
                    str(prior / "results/lora-epoch" / self.checkpoint.name),
                )
                raise StopBeforeTraining

            scope["run_training"] = fake_training
            with self.assertRaises(StopBeforeTraining):
                exec(stage[stage.index("import shutil") :], scope)  # noqa: S102
        finally:
            os.chdir(previous_cwd)
