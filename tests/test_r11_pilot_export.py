import copy
import json
import tempfile
import unittest
from pathlib import Path

from r11_evaluate_adapter import verify_export
from r11_pilot_export import export_checkpoint
from r11_pilot_trainer import train_pilot
from r11_rationalize import digest, verify_model
from test_completion_trainer import SyntheticDataset
from training_checkpoint import load_checkpoint, save_checkpoint


def tiny_model():
    import mlx.core as mx
    from mlx import nn

    class Block(nn.Module):
        def __init__(self):
            super().__init__()
            self.linear = nn.Linear(4, 4, bias=False)
            self.linear.weight = mx.arange(16).reshape(4, 4) / 13

        def __call__(self, x):
            return self.linear(x)

    class Tiny(nn.Module):
        def __init__(self):
            super().__init__()
            self.layers = [Block()]

        def __call__(self, inputs):
            return self.layers[0](mx.eye(4)[inputs])

    return Tiny()


class PilotExportTests(unittest.TestCase):
    def setUp(self):
        import mlx.core as mx
        from mlx_lm.tuner.utils import linear_to_lora_layers

        self.cpu = mx.stream(mx.cpu)
        self.cpu.__enter__()
        self.rng = [mx.array(key) for key in mx.random.state]
        mx.eval(self.rng)
        self.directory = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        base = self.root / "base"
        base.mkdir()
        names = [
            "model.safetensors",
            "config.json",
            "tokenizer.json",
            "tokenizer_config.json",
        ]
        for name in names:
            (base / name).write_text(name)
        (base / "download-manifest.json").write_text(
            json.dumps(
                {
                    "conversion": {
                        "output_sha256": {name: digest(base / name) for name in names}
                    }
                }
            )
        )
        self.config = {
            "fine_tune_type": "lora",
            "num_layers": 1,
            "lora_parameters": {
                "rank": 2,
                "scale": 2.0,
                "dropout": 0.0,
                "keys": ["linear"],
            },
        }
        caller = {
            "model_path": str(base),
            "model_identity": verify_model(base),
            "lora_config": self.config,
            "base_parameter_count": 16,
            "asr_parameter_count": 0,
        }
        self.model = tiny_model()
        self.model.freeze()
        linear_to_lora_layers(self.model, 1, self.config["lora_parameters"])
        data = SyntheticDataset(4)
        for row in data.rows:
            row["source_id"] = row["id"]
        train_pilot(
            self.model,
            data,
            provenance=caller,
            checkpoint_dir=self.root / "checkpoints",
            updates=3,
            checkpoint_steps=[1, 3],
            peak_lr=0.01,
        )
        self.checkpoint = self.root / "checkpoints/step-000003"
        self.provenance = json.loads((self.checkpoint / "checkpoint.json").read_text())[
            "provenance"
        ]

    def tearDown(self):
        import mlx.core as mx

        for current, saved in zip(mx.random.state, self.rng, strict=True):
            current[:] = saved
        self.cpu.__exit__(None, None, None)

    def test_real_trainer_checkpoint_roundtrips_through_stock_adapter_loader(self):
        import mlx.core as mx
        from mlx_lm.tuner.utils import load_adapters

        output = self.root / "export"
        report = export_checkpoint(self.checkpoint, output, self.provenance)
        loaded = load_adapters(tiny_model(), str(output))
        loaded.eval()
        self.model.eval()
        inputs = mx.array([[0, 1, 2]])
        self.assertEqual(self.model(inputs).tolist(), loaded(inputs).tolist())
        self.assertFalse(report["quality_claim"])
        self.assertFalse(report["checkpoint_selected"])
        self.assertEqual(report["adapter_parameters"], 16)
        with self.assertRaisesRegex(ValueError, "fresh output"):
            export_checkpoint(self.checkpoint, output, self.provenance)
        self.assertFalse((output / "state.safetensors").exists())

    def test_tampered_base_and_checkpoint_are_rejected_before_export(self):
        base = Path(self.provenance["caller"]["model_path"]) / "config.json"
        original = base.read_bytes()
        base.write_text("changed")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            export_checkpoint(self.checkpoint, self.root / "base-bad", self.provenance)
        base.write_bytes(original)
        (self.checkpoint / "state.safetensors").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "integrity"):
            export_checkpoint(self.checkpoint, self.root / "state-bad", self.provenance)
        self.assertFalse((self.root / "state-bad").exists())

    def test_evaluation_verifies_export_and_rejects_changed_adapter(self):
        output = self.root / "evaluation"
        export_checkpoint(self.checkpoint, output, self.provenance)
        identity = verify_export(output)
        self.assertEqual(identity["report"]["optimizer_steps"], 3)
        self.assertEqual(identity["directory"], str(output))
        weights = output / "adapters.safetensors"
        weights.write_bytes(weights.read_bytes() + b"tampered")
        with self.assertRaises(ValueError):
            verify_export(output)

    def test_nonfinite_rank_and_unplanned_boundary_fail_closed(self):
        import mlx.core as mx

        progress, trees = load_checkpoint(self.checkpoint, provenance=self.provenance)
        cases = [("nan", 3), ("rank", 3), ("unplanned", 2)]
        for name, step in cases:
            changed = copy.deepcopy(trees)
            if name == "nan":
                changed["adapter"]["layers"][0]["linear"]["lora_b"] = mx.full(
                    (2, 4), float("nan")
                )
            elif name == "rank":
                changed["adapter"]["layers"][0]["linear"]["lora_b"] = mx.ones((3, 4))
            path = self.root / name
            save_checkpoint(
                path,
                provenance=self.provenance,
                progress={**progress, "optimizer_steps": step},
                trees=changed,
            )
            with self.assertRaises(ValueError):
                export_checkpoint(path, self.root / (name + "-export"), self.provenance)
            self.assertFalse((self.root / (name + "-export")).exists())
