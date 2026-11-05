import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from r11_evaluate_adapter import adapter_backend, control_arguments
from test_r11_pilot_export import tiny_model


class AdapterEvaluationTests(unittest.TestCase):
    def test_only_output_changes_in_frozen_control_command(self):
        command = [
            "python",
            "-m",
            "lifemate.cli",
            "infer",
            "--output",
            "control.jsonl",
            "--backend",
            "mlx",
            "--fewshot-token-budget",
            "2048",
        ]
        actual = control_arguments({"command": command}, Path("fresh.jsonl"))
        expected = command[3:]
        expected[2] = "fresh.jsonl"
        self.assertEqual(actual, expected)
        self.assertEqual(command[5], "control.jsonl")
        for extra in (["--limit", "10"], ["--resume"]):
            with self.assertRaisesRegex(ValueError, "complete frozen"):
                control_arguments({"command": command + extra}, Path("fresh.jsonl"))

    def test_real_stock_loader_changes_predictions_and_resets_cache(self):
        import mlx.core as mx
        from mlx.utils import tree_flatten
        from mlx_lm.tuner.utils import linear_to_lora_layers

        from lifemate import backends

        with tempfile.TemporaryDirectory(dir=".") as folder, mx.stream(mx.cpu):
            directory = Path(folder)
            config = {
                "fine_tune_type": "lora",
                "num_layers": 1,
                "lora_parameters": {
                    "rank": 2,
                    "scale": 1.0,
                    "dropout": 0.0,
                    "keys": ["linear"],
                },
            }
            model = tiny_model()
            model.freeze()
            linear_to_lora_layers(model, 1, config["lora_parameters"])
            model.layers[0].linear.lora_a = mx.ones((4, 2))
            model.layers[0].linear.lora_b = mx.ones((2, 4))
            mx.save_safetensors(
                str(directory / "adapters.safetensors"),
                dict(tree_flatten(model.trainable_parameters())),
            )
            (directory / "adapter_config.json").write_text(json.dumps(config))

            class Backend:
                def __init__(self):
                    self.model = tiny_model()
                    self.cached_tokens = [123]

                def start_sample(self):
                    self.cached_tokens = []

            backend = Backend()
            inputs = mx.array([[0, 1, 2]])
            baseline = backend.model(inputs).tolist()
            identity = {
                "directory": str(directory),
                "report": {"model_path": "base"},
            }
            with patch.object(backends, "load_backend", return_value=backend) as old:
                with adapter_backend(identity):
                    loaded = backends.load_backend("mlx", "base", 16384)
                    self.assertEqual(
                        loaded.model(inputs).tolist(), model(inputs).tolist()
                    )
                    self.assertNotEqual(loaded.model(inputs).tolist(), baseline)
                    self.assertEqual(loaded.cached_tokens, [])
                    self.assertFalse(loaded.model.training)
                    with self.assertRaises(ValueError):
                        backends.load_backend("mlx", "base", 16384)
                self.assertIs(backends.load_backend, old)
                old.assert_called_once_with("mlx", "base", 16384, True)

    def test_wrong_backend_or_base_rejected_before_loading_and_patch_restored(self):
        from lifemate import backends

        identity = {"directory": "adapter", "report": {"model_path": "base"}}
        for name, model in [("transformers", "base"), ("mlx", "other")]:
            with patch.object(backends, "load_backend") as old:
                with self.assertRaises(ValueError), adapter_backend(identity):
                    backends.load_backend(name, model, 16384)
                self.assertIs(backends.load_backend, old)
                old.assert_not_called()


if __name__ == "__main__":
    unittest.main()
