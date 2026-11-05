import unittest

from r11_mlx_backward_probe import configure_training_mode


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


if __name__ == "__main__":
    unittest.main()
