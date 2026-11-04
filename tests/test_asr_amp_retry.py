"""Exercise overflow control without loading any ASR model or CUDA weights."""

import math
import types
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

import numpy as np

from train_asr_comparison import update


class Loss:
    def __float__(self):
        return 2.0

    def __truediv__(self, divisor):
        return self

    def detach(self):
        return 2.0

    def backward(self):
        pass


class Scaler:
    def __init__(self):
        self.value = 128.0

    def scale(self, loss):
        return loss

    def unscale_(self, optimizer):
        pass

    def get_scale(self):
        return self.value

    def update(self, new_scale=None):
        if new_scale is not None:
            self.value = new_scale

    def step(self, optimizer):
        optimizer.step()


def fixture(norms):
    seen = []

    def loss(row):
        seen.append(row)
        return Loss()

    backend = types.SimpleNamespace(
        loss=loss,
        model=types.SimpleNamespace(
            train=Mock(),
            named_buffers=lambda: [],
            parameters=lambda: [types.SimpleNamespace(requires_grad=True)],
        ),
    )
    torch = types.SimpleNamespace(
        get_rng_state=lambda: "cpu-state",
        set_rng_state=Mock(),
        float16="float16",
        cuda=types.SimpleNamespace(
            get_rng_state_all=lambda: ["gpu-state"], set_rng_state_all=Mock()
        ),
        autocast=lambda *args, **kwargs: nullcontext(),
        no_grad=nullcontext,
        isfinite=lambda value: math.isfinite(float(value)),
        nn=types.SimpleNamespace(
            utils=types.SimpleNamespace(clip_grad_norm_=Mock(side_effect=norms))
        ),
    )
    return backend, torch, seen


class AMPRetryTests(unittest.TestCase):
    def test_overflow_retries_the_same_examples_and_steps_optimizer_once(self):
        backend, torch, seen = fixture([float("inf"), 1.0])
        optimizer, scaler = (
            types.SimpleNamespace(step=Mock(), zero_grad=Mock()),
            Scaler(),
        )
        numpy_state = np.random.get_state()
        with patch.dict("sys.modules", {"torch": torch}), patch("builtins.print"):
            result = update(backend, ["a", "b"], optimizer, scaler)
        self.assertEqual(seen, ["a", "b", "a", "b"])
        self.assertEqual(result, 2.0)
        self.assertEqual(scaler.get_scale(), 64.0)
        optimizer.step.assert_called_once()
        self.assertEqual(optimizer.zero_grad.call_count, 2)
        torch.set_rng_state.assert_called_once_with("cpu-state")
        torch.cuda.set_rng_state_all.assert_called_once_with(["gpu-state"])
        np.testing.assert_array_equal(numpy_state[1], np.random.get_state()[1])

    def test_persistent_overflow_is_bounded_and_never_advances_optimizer(self):
        backend, torch, seen = fixture([float("inf")] * 16)
        optimizer, scaler = (
            types.SimpleNamespace(step=Mock(), zero_grad=Mock()),
            Scaler(),
        )
        with (
            patch.dict("sys.modules", {"torch": torch}),
            patch("builtins.print"),
            self.assertRaisesRegex(FloatingPointError, "16"),
        ):
            update(backend, ["a"], optimizer, scaler)
        self.assertEqual(seen, ["a"] * 16)
        optimizer.step.assert_not_called()


if __name__ == "__main__":
    unittest.main()
