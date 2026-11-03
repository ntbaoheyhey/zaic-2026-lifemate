import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_p2_llm_continuation import verified_checkpoint


class ContinuationTests(unittest.TestCase):
    def test_resume_requires_successful_updates_and_unchanged_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result, dataset = root / "result", root / "dataset"
            checkpoint = result / "checkpoint-000006"
            checkpoint.mkdir(parents=True)
            dataset.mkdir()
            data = dataset / "train.jsonl"
            data.write_text("synthetic data\n")
            manifest = {
                "files_sha256": {
                    data.name: hashlib.sha256(data.read_bytes()).hexdigest()
                }
            }
            (dataset / "manifest.json").write_text(json.dumps(manifest))
            progress = {
                "step": 6,
                "optimizer_updates": 5,
                "cursor": 40,
                "finished": False,
            }
            provenance = {"bundle": manifest, "config": {"seed": 2026}}
            run = {"checkpoint": checkpoint.name, "provenance": provenance}
            (result / "run.json").write_text(json.dumps(run))
            summary = result / "summary.json"
            summary.write_text(json.dumps({"progress": progress}))
            (checkpoint / "progress.json").write_text(
                json.dumps({"progress": progress, "provenance": provenance})
            )
            for name in ["adapter_model.safetensors", "training.pt"]:
                (checkpoint / name).write_bytes(b"synthetic checkpoint")
            selected, hashes = verified_checkpoint(result, dataset)
            self.assertEqual(selected, checkpoint.resolve())
            self.assertEqual(len(hashes), 3)
            data.write_text("changed data\n")
            with self.assertRaisesRegex(ValueError, "bytes changed"):
                verified_checkpoint(result, dataset)
            data.write_text("synthetic data\n")
            summary.write_text(
                json.dumps({"progress": {**progress, "optimizer_updates": 0}})
            )
            with self.assertRaisesRegex(ValueError, "five successful"):
                verified_checkpoint(result, dataset)
            summary.write_text(json.dumps({"progress": {**progress, "finished": True}}))
            with self.assertRaisesRegex(ValueError, "unfinished epoch"):
                verified_checkpoint(result, dataset)
