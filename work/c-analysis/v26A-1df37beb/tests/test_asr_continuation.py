import copy
import tempfile
import unittest
from pathlib import Path

from kaggle_inputs import verify_files
from prepare_asr_continuation import continuation_notebook, frozen_payload
from train_asr_lora_cuda import digest, write


class ASRContinuationTests(unittest.TestCase):
    def test_notebook_only_changes_job_and_smoke_resume_controls(self):
        document = {
            "cells": [
                {
                    "cell_type": "code",
                    "source": ["JOB='prior'\nSMOKE = True\nRESUME = False\n"],
                    "outputs": ["old output"],
                },
                {"cell_type": "code", "source": ["x = 1\n"], "outputs": []},
            ]
        }
        before = copy.deepcopy(document)
        result = continuation_notebook(document, "prior", "next")
        self.assertEqual(document, before)
        self.assertEqual(result["cells"][1]["source"], document["cells"][1]["source"])
        self.assertIn("SMOKE = False", "".join(result["cells"][0]["source"]))
        self.assertIn("RESUME = True", "".join(result["cells"][0]["source"]))
        self.assertEqual(result["cells"][0]["outputs"], [])
        with self.assertRaises(ValueError):
            continuation_notebook(result, "next", "again")

    def test_frozen_resume_retains_every_original_payload_byte_and_hashes_checkpoint(
        self,
    ):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prior = root / "prior"
            payload = prior / "payload"
            write(payload / "training-config.json", {"epochs": 2})
            write(payload / "training-data/manifest.json", {"train": "synthetic"})
            trainer = payload / "scripts/train_asr_lora_cuda.py"
            trainer.parent.mkdir()
            trainer.write_text("# frozen trainer\n")
            hashes = {
                str(p.relative_to(payload)): digest(p)
                for p in payload.rglob("*")
                if p.is_file()
            }
            write(payload / "bundle-manifest.json", {"files_sha256": hashes})
            provenance = {
                "trainer_sha256": digest(trainer),
                "data_manifest_sha256": digest(payload / "training-data/manifest.json"),
                "config": {"epochs": 2},
            }
            result = prior / "results/asr-lora-result"
            checkpoint = result / "checkpoint-5"
            write(result / "summary.json", {"status": "smoke-complete", "steps": 5})
            write(
                result / "run.json",
                {"checkpoint": checkpoint.name, "provenance": provenance},
            )
            write(checkpoint / "lifemate-provenance.json", provenance)
            write(
                checkpoint / "trainer_state.json", {"global_step": 5, "max_steps": 792}
            )
            for name in (
                "optimizer.pt",
                "scheduler.pt",
                "rng_state.pth",
                "adapter_model.safetensors",
            ):
                (checkpoint / name).write_bytes(b"synthetic")
            destination, selected = frozen_payload(prior, root / "next")
            self.assertEqual(selected, checkpoint)
            manifest = verify_files(destination, "bundle-manifest.json")
            for name, expected in hashes.items():
                self.assertEqual(digest(destination / name), expected)
                self.assertEqual(manifest["files_sha256"][name], expected)
            self.assertIn("resume-checkpoint/optimizer.pt", manifest["files_sha256"])
            trainer.write_text("# changed source\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                frozen_payload(prior, root / "rejected")
