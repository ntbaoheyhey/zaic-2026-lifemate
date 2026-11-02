import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("train_lora", SCRIPTS / "train_lora.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RunnerMetadataTests(unittest.TestCase):
    def test_unquantized_count_does_not_use_packed_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "config.json").write_text("{}")
            headers = {
                "weight": {"shape": [3, 4], "dtype": "BF16"},
                "norm": {"shape": [4], "dtype": "F32"},
            }
            with (
                patch.object(runner, "read_headers", return_value=(headers, [])),
                patch.object(runner, "audit") as packed,
            ):
                self.assertEqual(runner.real_parameter_count(folder), 16)
                packed.assert_not_called()
                headers["weight"]["dtype"] = "U32"
                with self.assertRaises(ValueError):
                    runner.real_parameter_count(folder)

    def test_hf_and_mlx_prefix_normalization_and_collision(self):
        tensor = {"shape": [2, 4], "dtype": "BF16"}
        old = {"model.language_model.layers.16.mlp.up_proj.weight": tensor}
        result = runner.canonical_headers(old)
        key = "language_model.model.layers.16.mlp.up_proj.weight"
        self.assertEqual(result, {key: tensor})
        self.assertEqual(
            old, {"model.language_model.layers.16.mlp.up_proj.weight": tensor}
        )
        with self.assertRaises(ValueError):
            runner.canonical_headers({**old, key: tensor})

    def test_strict_real_and_declared_budget_boundaries(self):
        self.assertEqual(
            runner.parameter_budget(4_600_000_000, 900_000_000, 16_000_000)["total"],
            5_516_000_000,
        )
        for values in [
            (4_999_999_999, 0, 1),
            (4_000_000_000, 1_999_999_999, 1),
            (-1, 1, 1),
        ]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                runner.parameter_budget(*values)

    def test_checkpoint_revision_and_precision_must_match(self):
        entry = {
            "repo_id": "conversion",
            "revision": "conversion-pin",
            "base_model": "base",
            "base_revision": "base-pin",
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "download-manifest.json").write_text(
                json.dumps({"repo_id": "base", "revision": "base-pin"})
            )
            (root / "config.json").write_text(json.dumps({"model_type": "qwen3_5"}))
            self.assertEqual(
                runner.verify_checkpoint(root, entry, "bf16")["model_type"], "qwen3_5"
            )
            with self.assertRaises(ValueError):
                runner.verify_checkpoint(root, entry, "4bit")
            (root / "config.json").write_text(json.dumps({"quantization": {"bits": 4}}))
            with self.assertRaises(ValueError):
                runner.verify_checkpoint(root, entry, "bf16")
            (root / "download-manifest.json").write_text(
                json.dumps({"repo_id": "base", "revision": "wrong"})
            )
            with self.assertRaises(ValueError):
                runner.verify_checkpoint(root, entry, "bf16")


class RunnerAdapterTests(unittest.TestCase):
    def test_actual_adapter_count_and_frozen_base_on_cpu(self):
        import mlx.core as mx
        from mlx import nn
        from mlx.utils import tree_flatten

        class Layer(nn.Module):
            def __init__(self):
                super().__init__()
                self.linear = nn.Linear(4, 2, bias=False)

        class Model(nn.Module):
            def __init__(self):
                super().__init__()
                self.layers = [Layer()]

        with mx.stream(mx.cpu):
            model = Model()
            base = mx.array(model.layers[0].linear.weight)
            plan = {
                "num_layers": 1,
                "lora_parameters": {
                    "rank": 2,
                    "scale": 2.0,
                    "dropout": 0.05,
                    "keys": ["linear"],
                },
                "planned_adapter_parameters": 12,
                "module_count": 1,
            }
            self.assertEqual(
                runner.attach_adapters(model, plan), {"parameters": 12, "modules": 1}
            )
            self.assertTrue(
                all(
                    name.endswith((".lora_a", ".lora_b"))
                    for name, _ in tree_flatten(model.trainable_parameters())
                )
            )
            self.assertTrue(
                mx.array_equal(base, model.layers[0].linear.linear.weight).item()
            )
            wrong = copy.deepcopy(plan)
            wrong["planned_adapter_parameters"] += 1
            with self.assertRaises(ValueError):
                runner.attach_adapters(Model(), wrong)
