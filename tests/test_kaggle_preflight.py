import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_inputs import prepare_input, sha256_file
from kaggle_preflight import preflight, setup_cell
from prepare_kaggle_v5_audio import (
    apply_best_snapshot,
    linear_kernel_plan,
    measurement_selection,
)


class KagglePreflightTests(unittest.TestCase):
    def test_audio_snapshot_preserves_new_best_flags_and_rejects_bank_drift(self):
        meta = {
            "model_key": "synthetic",
            "best_id": "old",
            "fewshot": {"source_pin": {"hash": "same"}},
        }
        best = {
            "id": "new",
            "commit": "new-commit",
            "controller": "native",
            "flags": [
                "--block-repeated-calls",
                "--fewshot-token-budget",
                "2048",
                "--min-generation-seconds",
                "3",
            ],
            "inference": {
                "timeout": 30,
                "max_steps": 10,
                "max_tokens": 256,
                "context_limit": 16384,
            },
            "llm": {"model_key": "synthetic", "adapter": None},
            "asr": {
                "model_key": "qwen3-asr",
                "context": "none",
                "postprocess": "none",
                "language": "Vietnamese",
                "max_tokens": 256,
            },
        }
        updated = apply_best_snapshot(meta, best, {"hash": "same"})
        self.assertEqual(updated["config"]["min_generation_seconds"], 3)
        self.assertEqual(updated["config"]["fewshot_token_budget"], 2048)
        self.assertEqual(updated["best_id"], "new")
        self.assertEqual(meta["best_id"], "old")
        with self.assertRaisesRegex(ValueError, "audited package"):
            apply_best_snapshot(meta, best, {"hash": "different"})
        plan = linear_kernel_plan("fla")
        self.assertEqual(plan["arm"], "b1-fla")
        self.assertFalse(any("causal-conv1d" in name for name in plan["requirements"]))

    def test_asr_eval_exact_setup_passes_four_layouts_without_loading_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "dataset"
            data = payload / "evaluation-data"
            (data / "audio").mkdir(parents=True)
            (data / "audio/synthetic.wav").write_bytes(b"synthetic")
            (data / "requests.json").write_text(
                json.dumps([{"id": "synthetic", "audio": ["audio/synthetic.wav"]}])
            )
            (data / "manifest.json").write_text(
                json.dumps(
                    {
                        "kind": "cuda-asr-eval-v1",
                        "partition": "train-heldout",
                        "ids": ["synthetic"],
                        "files_sha256": {
                            str(p.relative_to(data)): sha256_file(p)
                            for p in data.rglob("*")
                            if p.is_file()
                        },
                    }
                )
            )
            (payload / "models.json").write_text(
                '{"qwen3-asr":{"base_revision":"pinned"}}'
            )
            (payload / "bundle-manifest.json").write_text(
                json.dumps(
                    {
                        "kind": "k5-cuda-asr-eval-v51",
                        "files_sha256": {
                            str(p.relative_to(payload)): sha256_file(p)
                            for p in payload.rglob("*")
                            if p.is_file()
                        },
                    }
                )
            )
            notebook = root / "notebook.ipynb"
            notebook.write_text(
                json.dumps(
                    {
                        "metadata": {
                            "kernelspec": {"name": "python3", "language": "python"}
                        },
                        "cells": [setup_cell("asr-eval", "synthetic", "")],
                    }
                )
            )
            result = preflight(notebook, payload)
            self.assertEqual(len(result["layouts"]), 4)
            self.assertTrue(all(item["passed"] for item in result["layouts"]))

    def test_smoke_and_full_dev_a_selection_is_explicit(self):
        self.assertEqual(
            measurement_selection(152, "b1", False), {"samples": 152, "arms": ["b1"]}
        )
        self.assertEqual(
            measurement_selection(20, "both", True),
            {"samples": 2, "arms": ["b0", "b1"]},
        )
        with self.assertRaises(ValueError):
            measurement_selection(151, "b0", False)

    def fixture(self, root):
        dataset = root / "dataset"
        dataset.mkdir()
        config = {
            "g3_passed": True,
            "controller": "native",
            "model": {"repo_id": "synthetic", "revision": "pinned"},
        }
        (dataset / "config.json").write_text(json.dumps(config))
        (dataset / "models.json").write_text(
            json.dumps(
                {"qwen3.5-4b": {"base_model": "synthetic", "base_revision": "pinned"}}
            )
        )
        (dataset / "manifest.json").write_text(
            json.dumps(
                {"files_sha256": {p.name: sha256_file(p) for p in dataset.iterdir()}}
            )
        )
        notebook = root / "notebook.ipynb"
        notebook.write_text(
            json.dumps(
                {
                    "metadata": {
                        "kernelspec": {"name": "python3", "language": "python"}
                    },
                    "cells": [
                        setup_cell("llm-train", "synthetic", ""),
                        {
                            "cell_type": "code",
                            "metadata": {},
                            "source": ["raise RuntimeError('weights must not load')"],
                        },
                    ],
                }
            )
        )
        return dataset, notebook

    def test_exact_setup_accepts_all_four_layouts_without_model_cell(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset, notebook = self.fixture(Path(tmp))
            result = preflight(notebook, dataset)
            self.assertEqual(len(result["layouts"]), 4)
            self.assertTrue(all(row["passed"] for row in result["layouts"]))
            self.assertFalse(result["model_loaded"])

    def test_title_mismatch_rejected_before_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset, notebook = self.fixture(Path(tmp))
            metadata_path = notebook.parent / "kernel-metadata.json"
            metadata = {
                "id": "synthetic-owner/notebook-zaic26-smoke-02",
                "title": "[Notebook]ZAIC26_smoke_01",
            }
            metadata_path.write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "different Kaggle slug"):
                preflight(notebook, dataset)
            metadata["title"] = "[Notebook]ZAIC26_smoke_02"
            metadata_path.write_text(json.dumps(metadata))
            self.assertTrue(
                all(r["passed"] for r in preflight(notebook, dataset)["layouts"])
            )

    def test_missing_python_kernel_rejected_before_setup(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset, notebook = self.fixture(Path(tmp))
            document = json.loads(notebook.read_text())
            document["metadata"] = {}
            document["cells"][0]["source"] = [
                "raise RuntimeError('setup must not run without a kernel')"
            ]
            notebook.write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, "Python 3 kernelspec"):
                preflight(notebook, dataset)

    def test_corruption_and_unlisted_files_fail_before_load(self):
        for change in ("corrupt", "extra", "missing"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                dataset, notebook = self.fixture(Path(tmp))
                if change == "corrupt":
                    (dataset / "config.json").write_text("{}")
                elif change == "extra":
                    (dataset / "unexpected.txt").write_text("unexpected")
                else:
                    (dataset / "models.json").unlink()
                with self.assertRaises(ValueError):
                    preflight(notebook, dataset)

    def test_unknown_setup_and_ambiguous_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset, notebook = self.fixture(root)
            (dataset / "bundle.tar.gz").touch()
            with self.assertRaisesRegex(ValueError, "exactly one"):
                prepare_input(root, root / "temp", "llm-train")
            notebook.write_text('{"cells":[]}')
            with self.assertRaisesRegex(ValueError, "first code cell"):
                preflight(notebook, dataset)

    def test_allowlisted_revision_checked_even_with_valid_manifest_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset, notebook = self.fixture(Path(tmp))
            config = json.loads((dataset / "config.json").read_text())
            config["model"]["revision"] = "wrong"
            (dataset / "config.json").write_text(json.dumps(config))
            manifest = json.loads((dataset / "manifest.json").read_text())
            manifest["files_sha256"]["config.json"] = sha256_file(
                dataset / "config.json"
            )
            (dataset / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "allowlisted"):
                preflight(notebook, dataset)
