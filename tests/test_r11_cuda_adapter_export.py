import json
import tempfile
import unittest
from pathlib import Path

from r11_cuda_adapter_export import map_tensors
from r11_cuda_probe import KEYS


class CudaAdapterMappingTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        self.modules = [
            {
                "key": key,
                "module": "language_model.model.layers.31." + key,
                "lora_a_shape": [8, 4],
                "lora_b_shape": [4, 16],
            }
            for key in KEYS
        ]
        self.weights = {}
        for module in self.modules:
            for source, target in (("A", "a"), ("B", "b")):
                name = (
                    "base_model.model.model.language_model.layers.31."
                    + module["key"]
                    + f".lora_{source}.default.weight"
                )
                shape = list(reversed(module[f"lora_{target}_shape"]))
                self.weights[name] = (
                    np.arange(shape[0] * shape[1], dtype=np.float32).reshape(shape)
                    / 100
                )

    def test_all_fourteen_transposes_are_exact_and_reject_unexpected_tensors(self):
        import numpy as np

        result = map_tensors(self.weights, self.modules)
        self.assertEqual(len(result), 14)
        for module in self.modules:
            for source, target in (("A", "a"), ("B", "b")):
                old = (
                    "base_model.model.model.language_model.layers.31."
                    + module["key"]
                    + f".lora_{source}.default.weight"
                )
                np.testing.assert_array_equal(
                    result[module["module"] + f".lora_{target}"], self.weights[old].T
                )
        key = next(iter(self.weights))
        for bad in (
            {**self.weights, "unexpected": self.weights[key]},
            {**self.weights, key: self.weights[key].astype(np.float16)},
            {**self.weights, key: self.weights[key] * np.nan},
            {**self.weights, key: self.weights[key].T},
        ):
            with self.assertRaises(ValueError):
                map_tensors(bad, self.modules)

    def test_actual_qwen_quantized_model_roundtrips_stock_loader_on_cpu(self):
        import mlx.core as mx
        import numpy as np
        from mlx.utils import tree_flatten, tree_unflatten
        from mlx_lm.tuner.utils import load_adapters
        from safetensors.numpy import save_file
        from test_r11_materialized_prefix import tiny_qwen

        with mx.stream(mx.cpu), tempfile.TemporaryDirectory() as directory:
            model = tiny_qwen()
            model.eval()
            params = dict(tree_flatten(model.trainable_parameters()))
            modules, weights = [], {}
            for key in KEYS:
                prefix = "language_model.model.layers.31." + key
                modules.append(
                    {
                        "key": key,
                        "module": prefix,
                        "lora_a_shape": list(params[prefix + ".lora_a"].shape),
                        "lora_b_shape": list(params[prefix + ".lora_b"].shape),
                    }
                )
                for source, target in (("A", "a"), ("B", "b")):
                    shape = list(reversed(params[prefix + f".lora_{target}"].shape))
                    name = (
                        "base_model.model.model.language_model.layers.31."
                        + key
                        + f".lora_{source}.default.weight"
                    )
                    weights[name] = (
                        np.arange(shape[0] * shape[1], dtype=np.float32).reshape(shape)
                        / 10000
                    )
            converted = map_tensors(weights, modules)
            model.load_weights(
                [(k, mx.array(v)) for k, v in converted.items()], strict=False
            )
            inputs = mx.array([[1, 2, 3, 4]])
            expected = model(inputs)
            mx.eval(expected)
            named = dict(model.named_modules())
            model.update_modules(
                tree_unflatten(
                    [(m["module"], named[m["module"]].linear) for m in modules]
                )
            )
            output = Path(directory)
            save_file(converted, output / "adapters.safetensors")
            (output / "adapter_config.json").write_text(
                json.dumps(
                    {
                        "fine_tune_type": "lora",
                        "num_layers": 1,
                        "lora_parameters": {
                            "rank": 4,
                            "scale": 1.0,
                            "dropout": 0.0,
                            "keys": list(KEYS),
                        },
                    }
                )
            )
            loaded = load_adapters(model, directory)
            loaded.eval()
            np.testing.assert_array_equal(np.array(expected), np.array(loaded(inputs)))


if __name__ == "__main__":
    unittest.main()
