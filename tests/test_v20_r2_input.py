import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from submission_entrypoint import runtime_config
from v20_g0_r_worker import evaluation_metadata, restore_flat_r2


class R2InputTests(unittest.TestCase):
    def test_no_demo_package_passes_real_runtime_config_validation(self):
        original = {
            "config": {"fewshot_token_budget": 1024, "timeout": 30},
            "fewshot": {"directory": "demos"},
            "retrieval_arms": {"demo": "previous"},
            "merged_checkpoints": {"model": "old-model", "asr": "asr2"},
        }
        metadata = evaluation_metadata(original, {"variant": "G0-R"})
        self.assertEqual(runtime_config(metadata["config"])["timeout"], 30)
        self.assertNotIn("fewshot", metadata)
        self.assertNotIn("retrieval_arms", metadata)
        self.assertEqual(metadata["merged_checkpoints"], {"asr": "asr2"})
        self.assertIn("fewshot", original)
        metadata["config"]["timeout"] = 1
        self.assertEqual(original["config"]["timeout"], 30)

    def fixture(self, root):
        source = root / "input" / "selected-r2"
        source.mkdir(parents=True)
        contents = {
            "r2-run.json": b'{"checkpoint":"checkpoint-000060-000064"}',
            "r2-progress.json": b'{"updates":60,"skips":4}',
            "adapter_config.json": b'{"r":64}',
            "adapter_model.safetensors": b"selected final adapter",
        }
        for name, content in contents.items():
            (source / name).write_bytes(content)
        pins = {
            name: hashlib.sha256(content).hexdigest()
            for name, content in contents.items()
        }
        spec = {
            "checkpoint": "checkpoint-000060-000064",
            "training_run_sha256": pins["r2-run.json"],
            "progress_sha256": pins["r2-progress.json"],
            "adapter_sha256": {
                name: pins[name]
                for name in ("adapter_config.json", "adapter_model.safetensors")
            },
        }
        stage = root / "stage"
        stage.mkdir()
        return source, stage, spec

    def test_flat_transfer_restores_consumer_layout_without_changing_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, stage, spec = self.fixture(root)
            training = restore_flat_r2(root / "input", stage, spec)
            self.assertEqual(
                (training / "run.json").read_bytes(),
                (source / "r2-run.json").read_bytes(),
            )
            checkpoint = training / spec["checkpoint"]
            self.assertEqual(
                (checkpoint / "progress.json").read_bytes(),
                (source / "r2-progress.json").read_bytes(),
            )
            for name in spec["adapter_sha256"]:
                self.assertEqual(
                    (checkpoint / name).read_bytes(), (source / name).read_bytes()
                )

    def test_changed_adapter_is_rejected_before_staging(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, stage, spec = self.fixture(root)
            (source / "adapter_model.safetensors").write_bytes(b"wrong checkpoint")
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                restore_flat_r2(root / "input", stage, spec)
            self.assertEqual(list(stage.iterdir()), [])

    def test_ambiguous_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, stage, spec = self.fixture(root)
            (source.parent / "r2-run.json").write_bytes(
                (source / "r2-run.json").read_bytes()
            )
            with self.assertRaisesRegex(ValueError, "found 2"):
                restore_flat_r2(root / "input", stage, spec)
