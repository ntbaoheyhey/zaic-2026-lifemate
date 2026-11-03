import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location(
    "train_lora_cuda", SCRIPTS / "train_lora_cuda.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CudaLoraMetadataTests(unittest.TestCase):
    def test_nf4_counts_original_tensor_shapes_instead_of_packed_storage(self):
        packed = SimpleNamespace(
            numel=lambda: 12,
            quant_state=SimpleNamespace(shape=(4, 6), quant_type="nf4"),
        )
        plain = SimpleNamespace(numel=lambda: 5)
        self.assertEqual(module.logical_parameter_count([packed, plain]), 29)
        packed.quant_state.quant_type = "unsupported"
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            module.logical_parameter_count([packed])
        missing = type("Params4bit", (), {"quant_state": None})()
        with self.assertRaisesRegex(ValueError, "no original shape"):
            module.logical_parameter_count([missing])

    def test_nf4_requires_pinned_version_and_preserves_length_and_gpu_rung(self):
        self.assertEqual(module.quantization_mode({}), "none")
        config = {
            "base_quantization": "nf4",
            "bitsandbytes_version": "0.50.2",
            "max_seq_length": 6144,
            "cuda_placement": "two-gpu-layer-split",
            "expected_base_parameters": 100,
        }
        self.assertEqual(module.quantization_mode(config), "nf4")
        for key, value in [
            ("bitsandbytes_version", "different"),
            ("max_seq_length", 8072),
            ("cuda_placement", "single"),
        ]:
            with self.assertRaises(ValueError):
                module.quantization_mode({**config, key: value})

    def test_two_gpu_map_preserves_whole_layers_and_shared_head(self):
        mapping = module.layer_device_map(32, 2)
        self.assertNotIn("", mapping)
        self.assertEqual(
            mapping["model.language_model.embed_tokens"], mapping["lm_head"]
        )
        self.assertEqual(mapping["lm_head"], 0)
        self.assertFalse(
            any(a != b and b.startswith(a + ".") for a in mapping for b in mapping)
        )
        self.assertEqual(mapping["model.language_model.layers.15"], 0)
        self.assertEqual(mapping["model.language_model.layers.16"], 1)
        self.assertEqual(mapping["model.language_model.norm"], 1)
        with self.assertRaises(ValueError):
            module.layer_device_map(32, 1)

    def test_selection_keeps_only_named_projections_in_final_layers(self):
        names = [
            "model.language_model.layers.0.mlp.up_proj",
            "model.language_model.layers.1.mlp.up_proj",
            "model.language_model.layers.1.self_attn.q_proj",
            "model.visual.blocks.1.mlp.up_proj",
            "model.language_model.layers.1.norm",
        ]
        selected = module.selected_modules(
            names, {"mlp.up_proj", "self_attn.q_proj"}, 2, 1
        )
        self.assertEqual(selected, names[1:3])
        with self.assertRaises(ValueError):
            module.selected_modules(names, {"missing"}, 2, 1)

    def test_bundle_rejects_modified_or_unlisted_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "config.json").write_text(
                json.dumps({"g3_passed": True, "controller": "native"})
            )
            h = hashlib.sha256((root / "config.json").read_bytes()).hexdigest()
            (root / "manifest.json").write_text(
                json.dumps({"files_sha256": {"config.json": h}})
            )
            module.verify_bundle(root)
            (root / "extra.py").write_text("pass\n")
            with self.assertRaises(ValueError):
                module.verify_bundle(root)
            (root / "extra.py").unlink()
            (root / "config.json").write_text("{}")
            with self.assertRaises(ValueError):
                module.verify_bundle(root)

    def test_resume_requires_same_provenance_and_never_rewinds(self):
        with tempfile.TemporaryDirectory() as folder:
            provenance = {"hash": "same"}
            saved = {"provenance": provenance, "progress": {"cursor": 80}}
            module.validate_resume_metadata(folder, provenance, saved)
            module.write(
                Path(folder) / "run.json",
                {
                    "provenance": provenance,
                    "status": "running",
                    "progress": {"cursor": 88},
                },
            )
            with self.assertRaises(ValueError):
                module.validate_resume_metadata(folder, provenance, saved)
            with self.assertRaises(ValueError):
                module.validate_resume_metadata(folder, {"hash": "changed"}, saved)

    def test_schedule_uses_optimizer_steps(self):
        self.assertEqual(module.lr_at(0, 100, 0.01), 0.002)
        self.assertEqual(module.lr_at(4, 100, 0.01), 0.01)
        self.assertEqual(module.lr_at(99, 100, 0.01), 0)
        with self.assertRaises(ValueError):
            module.lr_at(100, 100, 0.01)

    def test_completed_epoch_checkpoint_cannot_restart_in_a_new_output(self):
        with tempfile.TemporaryDirectory() as folder:
            provenance = {"hash": "same"}
            saved = {
                "provenance": provenance,
                "progress": {"cursor": 100, "finished": True},
            }
            with self.assertRaisesRegex(ValueError, "already completed"):
                module.validate_resume_metadata(folder, provenance, saved)
