import unittest

import numpy as np
from r11_mlx_backward_probe import audit_update, configure_training_mode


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


if __name__ == "__main__":
    unittest.main()
