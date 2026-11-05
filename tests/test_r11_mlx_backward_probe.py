import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from r11_mlx_backward_probe import (
    audit_update,
    configure_training_mode,
    read_training_pair,
)


class Layer:
    def __init__(self, trainable):
        self.trainable = trainable
        self.training = False

    def trainable_parameters(self):
        return {"adapter": 1} if self.trainable else {}

    def eval(self):
        self.training = False


class Model:
    def __init__(self):
        self.layers = [Layer(False), Layer(True), Layer(False)]

    def train(self):
        for layer in self.layers:
            layer.training = True


class FrozenPrefixTests(unittest.TestCase):
    def test_nested_empty_parameter_containers_do_not_end_frozen_prefix(self):
        model = Model()
        model.layers[0].trainable_parameters = lambda: {
            "attention": {"q_proj": {}, "k_proj": {}},
            "blocks": [{}, {"norm": {}}],
        }
        model.layers[1].trainable_parameters = lambda: {
            "attention": {"lora_b": np.zeros((2, 2))}
        }
        self.assertEqual(configure_training_mode(model, True), 1)
        self.assertEqual(
            [layer.training for layer in model.layers], [False, True, True]
        )

    def test_real_nested_mlx_frozen_modules_on_cpu(self):
        try:
            import mlx.core as mx
            from mlx import nn
        except ImportError:
            self.skipTest("MLX is unavailable")

        class NestedModel(nn.Module):
            def __init__(self):
                super().__init__()
                self.layers = [nn.Sequential(nn.Linear(2, 2)) for _ in range(3)]

        with mx.stream(mx.cpu):
            model = NestedModel()
            model.layers[0].freeze()
            model.layers[2].freeze()
            self.assertTrue(model.layers[0].trainable_parameters())
            self.assertEqual(configure_training_mode(model, True), 1)
            self.assertEqual(
                [layer.training for layer in model.layers], [False, True, True]
            )

    def test_frozen_layer_after_adapter_stays_differentiable(self):
        model = Model()
        self.assertEqual(configure_training_mode(model, True), 1)
        self.assertEqual(
            [layer.training for layer in model.layers], [False, True, True]
        )

    def test_blanket_control_keeps_frozen_prefix_in_training_mode(self):
        model = Model()
        self.assertEqual(configure_training_mode(model, False), 0)
        self.assertTrue(all(layer.training for layer in model.layers))

    def test_update_must_change_adapter_and_preserve_frozen_parameters(self):
        before = {"weight": np.array([1.0]), "lora_b": np.array([0.0])}
        after = {**before, "lora_b": np.array([0.01])}
        result = audit_update(before, after, {"lora_b"})
        self.assertTrue(result["adapter_only_update"])
        self.assertEqual(result["changed_adapter_tensors"], 1)
        self.assertFalse(
            audit_update(before, before, {"lora_b"})["adapter_only_update"]
        )
        after["weight"] = np.array([2.0])
        self.assertFalse(audit_update(before, after, {"lora_b"})["adapter_only_update"])

    def test_nonfinite_update_or_inventory_change_fails(self):
        before = {"lora_b": np.array([0.0])}
        after = {"lora_b": np.array([float("nan")])}
        self.assertFalse(audit_update(before, after, {"lora_b"})["adapter_only_update"])
        with self.assertRaisesRegex(ValueError, "inventory"):
            audit_update(before, {}, {"lora_b"})


class TrainingPairTests(unittest.TestCase):
    def test_stress_selection_rejects_source_length_and_fingerprint_changes(self):
        selection = {
            "dataset": "train.jsonl",
            "report": "report.json",
            "id": "example",
            "source_id": "source",
            "total_tokens": 8068,
        }
        row = {
            "id": "example",
            "source_id": "source",
            "total_tokens": 8068,
            "completion_tokens": 30,
        }
        report = {"files_sha256": {"train.jsonl": "pinned"}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "selection.json"
            path.write_text(json.dumps(selection))
            for change, message in [
                ({"source_id": "heldout"}, "identity"),
                ({"total_tokens": 8067}, "length"),
                ({"completion_tokens": 0}, "length"),
            ]:
                with (
                    patch.object(
                        Path,
                        "read_text",
                        side_effect=[json.dumps(selection), json.dumps(report)],
                    ),
                    patch("r11_mlx_backward_probe.digest", return_value="pinned"),
                    patch(
                        "r11_mlx_backward_probe.read_jsonl",
                        return_value=[{**row, **change}],
                    ),
                    self.assertRaisesRegex(ValueError, message),
                ):
                    read_training_pair(path)
            with (
                patch.object(
                    Path,
                    "read_text",
                    side_effect=[json.dumps(selection), json.dumps(report)],
                ),
                patch("r11_mlx_backward_probe.digest", return_value="changed"),
                self.assertRaisesRegex(ValueError, "fingerprint"),
            ):
                read_training_pair(path)


if __name__ == "__main__":
    unittest.main()
