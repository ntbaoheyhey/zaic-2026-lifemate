import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import test_kaggle_preflight

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_preflight import preflight
from prepare_asr_mix_llm import prepare, verify_render
from prepare_p2_llm_continuation import digest
from render_fewshot_training import asr_training_exposures


class ASRMixLLMTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        before = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, before)
        self.prior = Path("outputs/kaggle/prior")
        self.prior.mkdir(parents=True)
        dataset, notebook = test_kaggle_preflight.KagglePreflightTests().fixture(
            self.root
        )
        self.dataset = self.prior / "dataset"
        dataset.rename(self.dataset)
        kernel = self.prior / "kernel"
        kernel.mkdir()
        doc = self.read(notebook)
        doc["cells"].append(
            {
                "cell_type": "code",
                "metadata": {},
                "outputs": [],
                "source": ['command = ["trainer", "--stop-after", "5"]\n'],
            }
        )
        self.write(kernel / "notebook.ipynb", doc)
        self.write(
            kernel / "kernel-metadata.json",
            {"id": "synthetic-owner/prior", "is_private": True},
        )
        self.source = [
            {"id": "one", "input_mode": "gold", "completion": "gold target"},
            {"id": "two", "input_mode": "asr", "completion": "ASR target"},
        ]
        self.write_rows(self.dataset / "train.jsonl", self.source)
        self.write_rows(self.dataset / "train-heldout.jsonl", [{"id": "heldout"}])
        (self.dataset / "requirements.txt").write_text("synthetic-package==1\n")
        self.rendered = Path("outputs/rendered")
        self.rendered.mkdir()
        self.write_rows(
            self.rendered / "train-ready.jsonl",
            asr_training_exposures(self.source, "train", 4),
        )
        (self.rendered / "train-heldout-ready.jsonl").write_bytes(
            (self.dataset / "train-heldout.jsonl").read_bytes()
        )
        self.update_manifest()
        self.update_report()
        self.result = self.prior / "results/lora-smoke"
        checkpoint = self.result / "checkpoint-000005"
        checkpoint.mkdir(parents=True)
        saved = {
            "provenance": {"bundle": self.read(self.dataset / "manifest.json")},
            "progress": {"cursor": 40, "optimizer_updates": 5, "finished": False},
        }
        self.write(checkpoint / "progress.json", saved)
        for name in ("adapter_model.safetensors", "adapter_config.json", "training.pt"):
            (checkpoint / name).write_bytes(b"synthetic checkpoint")
        self.write(self.result / "run.json", {**saved, "checkpoint": checkpoint.name})

    @staticmethod
    def read(path):
        return json.loads(path.read_text())

    @staticmethod
    def write(path, obj):
        path.write_text(json.dumps(obj))

    @staticmethod
    def write_rows(path, values):
        path.write_text("".join(json.dumps(row) + "\n" for row in values))

    def update_manifest(self):
        manifest = self.read(self.dataset / "manifest.json")
        manifest["original_split_sha256"] = "original-train-pin"
        manifest["files_sha256"] = {
            p.name: digest(p)
            for p in self.dataset.iterdir()
            if p.name != "manifest.json"
        }
        self.write(self.dataset / "manifest.json", manifest)

    def update_report(self):
        self.write(
            self.rendered / "report.json",
            {
                "asr_train_copies": 4,
                "input_sha256": {"outputs/splits.json": "original-train-pin"},
                "files_sha256": {
                    str(p): digest(p) for p in self.rendered.glob("*-ready.jsonl")
                },
            },
        )

    def test_frozen_runtime_heldout_and_config_survive_four_layouts(self):
        originals = {
            p.name: p.read_bytes() for p in self.dataset.iterdir() if p.is_file()
        }
        result = prepare("next", "prior", self.rendered)
        self.assertTrue(result["heldout_unchanged"])
        target = Path("outputs/kaggle/next/dataset")
        for name, content in originals.items():
            self.assertEqual((self.dataset / name).read_bytes(), content)
            if name not in {"config.json", "train.jsonl", "manifest.json"}:
                self.assertEqual((target / name).read_bytes(), content)
        expected = self.read(self.dataset / "config.json")
        expected["job_id"] = "next"
        self.assertEqual(self.read(target / "config.json"), expected)
        notebook = Path("kaggle/jobs/next/notebook.ipynb")
        self.assertEqual(len(preflight(notebook, target)["layouts"]), 4)
        metadata = Path("kaggle/jobs/next/kernel-metadata.json")
        self.assertNotIn("synthetic-owner", metadata.read_text())
        self.assertTrue(self.read(metadata)["is_private"])
        with self.assertRaisesRegex(ValueError, "fresh"):
            prepare("next", "prior", self.rendered)

    def test_changed_gold_asr_target_new_row_or_copy_count_rejected(self):
        correct = asr_training_exposures(self.source, "train", 4)
        cases = []
        for index in (0, 1, 2):
            bad = copy.deepcopy(correct)
            bad[index]["completion"] = "changed target"
            cases.append(bad)
        cases.extend([correct[:-1], correct + [{"id": "new", "input_mode": "asr"}]])
        for bad in cases:
            with self.subTest(rows=len(bad)):
                self.write_rows(self.rendered / "train-ready.jsonl", bad)
                self.update_report()
                with self.assertRaisesRegex(ValueError, "exact repetitions"):
                    verify_render(self.dataset, self.rendered)

    def test_changed_heldout_and_unverified_render_fail_before_outputs(self):
        (self.rendered / "train-heldout-ready.jsonl").write_text("[]\n")
        with self.assertRaisesRegex(ValueError, "report"):
            prepare("next", "prior", self.rendered)
        self.update_report()
        with self.assertRaisesRegex(ValueError, "Heldout"):
            prepare("next", "prior", self.rendered)
        self.assertFalse(Path("outputs/kaggle/next").exists())

    def test_modified_source_rejected(self):
        runtime = self.dataset / "requirements.txt"
        runtime.write_text(runtime.read_text() + "unexpected-change\n")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            prepare("next", "prior", self.rendered)
        self.assertFalse(Path("outputs/kaggle/next").exists())

    def test_resumed_notebook_or_public_metadata_rejected(self):
        notebook = self.prior / "kernel/notebook.ipynb"
        doc = self.read(notebook)
        original = copy.deepcopy(doc)
        doc["cells"][-1]["source"] = ['command = ["trainer", "--resume", "old"]\n']
        self.write(notebook, doc)
        with self.assertRaisesRegex(ValueError, "fresh smoke"):
            prepare("next", "prior", self.rendered)
        self.write(notebook, original)
        metadata = self.prior / "kernel/kernel-metadata.json"
        self.write(metadata, {"id": "synthetic-owner/prior", "is_private": False})
        with self.assertRaisesRegex(ValueError, "private"):
            prepare("next", "prior", self.rendered)
        self.assertFalse(Path("outputs/kaggle/next").exists())


if __name__ == "__main__":
    unittest.main()
