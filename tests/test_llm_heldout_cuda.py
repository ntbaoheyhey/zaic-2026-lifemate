import copy
import json
import os
import shutil
import sys
import unittest
from pathlib import Path

import test_llm_heldout_comparison

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_llm_heldout_cuda import verify_input
from kaggle_preflight import preflight, setup_cell
from prepare_llm_heldout_comparison import prepare as prepare_common
from prepare_llm_heldout_cuda import prepare
from prepare_p2_llm_continuation import digest


class HeldoutCUDAInputTests(unittest.TestCase):
    def setUp(self):
        fixture = test_llm_heldout_comparison.MatchedHeldoutTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        before = Path.cwd()
        os.chdir(fixture.root)
        self.addCleanup(os.chdir, before)
        self.bundles = []
        for ident, original in (("fast", fixture.left), ("main", fixture.right)):
            root = Path("outputs/kaggle") / ident
            bundle = root / "dataset"
            shutil.copytree(original, bundle)
            config = self.read(bundle / "config.json")
            config.update(
                job_id=ident + "-smoke",
                model={"repo_id": "synthetic", "revision": "pinned"},
            )
            self.write(bundle / "config.json", config)
            self.write(
                bundle / "models.json",
                {"qwen3.5-4b": {"base_model": "synthetic", "base_revision": "pinned"}},
            )
            fixture.manifest(bundle)
            self.bundles.append(bundle)
            provenance = {
                "bundle": self.read(bundle / "manifest.json"),
                "config": config,
                "model_files": {"config.json": "synthetic-hash"},
                "packages": {"torch": "same"},
            }
            result = root / "results/lora-epoch"
            progress = {
                "step": 100,
                "optimizer_updates": 100,
                "finished": True,
                "best_checkpoint": "checkpoint-000050",
                "best_loss": 0.5,
                "evaluation_history": [
                    {"step": 50, "attempt": 50, "loss": 0.5},
                    {"step": 100, "attempt": 100, "loss": 0.6},
                ],
            }
            for step in (50, 100):
                checkpoint = result / f"checkpoint-{step:06d}"
                checkpoint.mkdir(parents=True)
                saved = {
                    **progress,
                    "step": step,
                    "optimizer_updates": step,
                    "evaluation_history": progress["evaluation_history"][: step // 50],
                }
                self.write(
                    checkpoint / "progress.json",
                    {"provenance": provenance, "progress": saved},
                )
                for name in (
                    "adapter_model.safetensors",
                    "adapter_config.json",
                    "training.pt",
                ):
                    (checkpoint / name).write_bytes(b"synthetic checkpoint")
            self.write(
                result / "run.json",
                {
                    "status": "complete",
                    "checkpoint": "checkpoint-000100",
                    "progress": progress,
                    "provenance": provenance,
                    "gpu": "synthetic-GPU",
                },
            )
            kernel = Path("outputs/kaggle") / (ident + "-smoke") / "kernel"
            kernel.mkdir(parents=True)
            self.write(
                kernel / "notebook.ipynb",
                {
                    "metadata": {
                        "kernelspec": {"name": "python3", "language": "python"}
                    },
                    "cells": [
                        setup_cell("llm-train", ident + "-smoke", ""),
                        {"cell_type": "code", "source": ["pass\n"], "metadata": {}},
                    ],
                },
            )
            self.write(
                kernel / "kernel-metadata.json",
                {"id": "synthetic-owner/" + ident, "is_private": True},
            )
        self.common = Path("outputs/common")
        prepare_common(*self.bundles, self.common)

    @staticmethod
    def read(path):
        return json.loads(path.read_text())

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value))

    def test_selected_adapters_preserve_runtime_and_pass_four_layouts(self):
        original = [digest(p / "manifest.json") for p in self.bundles]
        result = prepare("comparison", ["fast", "main"], self.common, 2)
        self.assertFalse(result["model_loaded"])
        portable = Path("outputs/kaggle/comparison/portable")
        checked = verify_input(portable / "heldout-evaluation", portable / "training")
        self.assertEqual(
            [c["checkpoint"] for c in checked["candidates"]], ["checkpoint-000050"] * 2
        )
        self.assertEqual(original, [digest(p / "manifest.json") for p in self.bundles])
        tracked = Path("kaggle/jobs/comparison")
        self.assertEqual(
            len(preflight(tracked / "notebook.ipynb", portable)["layouts"]), 4
        )
        self.assertNotIn(
            "synthetic-owner", (tracked / "kernel-metadata.json").read_text()
        )
        self.assertTrue(self.read(tracked / "kernel-metadata.json")["is_private"])
        with self.assertRaisesRegex(ValueError, "fresh"):
            prepare("comparison", ["fast", "main"], self.common)

    def test_unfinished_candidate_rejected_before_staging(self):
        path = Path("outputs/kaggle/fast/results/lora-epoch/run.json")
        record = self.read(path)
        record["progress"]["finished"] = False
        self.write(path, record)
        with self.assertRaisesRegex(ValueError, "finish its epoch"):
            prepare("comparison", ["fast"], self.common, 2)
        self.assertFalse(Path("outputs/kaggle/comparison").exists())

    def test_changed_common_rows_rejected(self):
        (self.common / "train-heldout.jsonl").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "heldout bytes"):
            prepare("comparison", ["fast"], self.common, 2)
        self.assertFalse(Path("outputs/kaggle/comparison").exists())

    def test_cuda_runtime_difference_rejected(self):
        prepare("comparison", ["fast", "main"], self.common, 2)
        portable = Path("outputs/kaggle/comparison/portable")
        path = portable / "heldout-evaluation/run.json"
        record = self.read(path)
        for key, value in (
            ("packages", {"torch": "changed"}),
            ("config", {"learning_rate": 5e-5}),
        ):
            changed = copy.deepcopy(record)
            changed["candidates"][1]["provenance"][key].update(value)
            self.write(path, changed)
            with self.assertRaisesRegex(ValueError, "runtime or hyperparameters"):
                verify_input(path.parent, portable / "training")

    def test_adapter_corruption_rejected_even_with_updated_input_hash(self):
        prepare("comparison", ["fast"], self.common, 2)
        portable = Path("outputs/kaggle/comparison/portable")
        path = portable / "heldout-evaluation/run.json"
        record = self.read(path)
        name = "candidates/0/adapter_model.safetensors"
        (path.parent / name).write_bytes(b"changed adapter")
        record["files_sha256"][name] = digest(path.parent / name)
        self.write(path, record)
        with self.assertRaisesRegex(ValueError, "Selected adapter bytes"):
            verify_input(path.parent, portable / "training")
