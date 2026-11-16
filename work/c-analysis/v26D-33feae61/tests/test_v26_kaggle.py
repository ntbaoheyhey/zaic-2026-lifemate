import json
import re
import tempfile
import unittest
from pathlib import Path

from v22_jobs import seal
from v26_kaggle import LIGHT, OWNED, original_kernel_metadata, sealed

from lifemate.run_io import atomic_json


class V26OperationTests(unittest.TestCase):
    def test_original_public_metadata_supports_both_retained_layouts(self):
        metadata = {"dataset_sources": ["fixture/input"], "kernel_sources": []}
        for name in ("kernel-metadata.json", "kernel/kernel-metadata.json"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                launch = Path(tmp)
                atomic_json(launch / name, metadata)
                self.assertEqual(original_kernel_metadata(launch), metadata)

    def test_original_public_metadata_rejects_missing_or_conflicting_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            launch = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing"):
                original_kernel_metadata(launch)
            metadata = {"dataset_sources": ["fixture/input"]}
            atomic_json(launch / "kernel-metadata.json", metadata)
            atomic_json(launch / "kernel/kernel-metadata.json", metadata)
            self.assertEqual(original_kernel_metadata(launch), metadata)
            atomic_json(
                launch / "kernel/kernel-metadata.json",
                {"dataset_sources": ["fixture/other-input"]},
            )
            with self.assertRaisesRegex(ValueError, "disagree"):
                original_kernel_metadata(launch)

    def test_sealed_inference_rejects_changed_payload_and_notebook(self):
        with tempfile.TemporaryDirectory() as tmp:
            launch = Path(tmp) / "v26d-fixture" / "launch"
            plan = {
                "job": "v26d-fixture",
                "authorization": "USER-APPROVED v26-D D3",
                "training": False,
                "hard_wall_seconds": 5400,
                "files": {},
                "pins": {},
            }
            pre = seal(plan, b"# Synthetic worker", launch)
            pre.update(panel="A152", passed=True)
            atomic_json(launch / "cpu-preflight.json", pre)
            self.assertEqual(sealed(launch)[0], plan)
            (launch / "input/v22-worker.py").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                sealed(launch)
            (launch / "input/v22-worker.py").write_bytes(b"# Synthetic worker")
            modified = json.loads((launch / "plan.local.json").read_text())
            modified["training"] = True
            atomic_json(launch / "plan.local.json", modified)
            with self.assertRaises(ValueError):
                sealed(launch)

    def test_collector_and_accounts_are_bounded(self):
        self.assertEqual(OWNED, {"acc4", "acc6", "acc17", "acc14", "acc16"})
        for name in (
            "p0/A152.jsonl",
            "p1/A152.traces.jsonl",
            "p0/public.run.json",
            "wall-result.json",
            "p1/public.log",
        ):
            self.assertTrue(re.fullmatch(LIGHT, name), name)
        for name in (
            "adapter_model.safetensors",
            "fit/optimizer.pt",
            "p0/scoring.jsonl",
            "../p0/public.jsonl",
            "public-input/data/state.json",
        ):
            self.assertFalse(re.fullmatch(LIGHT, name), name)

    def test_only_registered_measurement_stages_are_admitted(self):
        for stage in ("D3", "D4", "D5", "unknown"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as tmp:
                launch = Path(tmp) / "v26d-fixture" / "launch"
                plan = {
                    "job": "v26d-fixture",
                    "authorization": f"USER-APPROVED v26-D {stage}",
                    "training": False,
                    "hard_wall_seconds": 5400,
                    "files": {},
                    "pins": {},
                }
                pre = seal(plan, b"# Synthetic worker", launch)
                pre.update(panel="A152", passed=True)
                atomic_json(launch / "cpu-preflight.json", pre)
                if stage in ("D3", "D4"):
                    self.assertEqual(sealed(launch)[0], plan)
                else:
                    with self.assertRaises(ValueError):
                        sealed(launch)


if __name__ == "__main__":
    unittest.main()
