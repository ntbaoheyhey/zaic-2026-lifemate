import math
import unittest

import mlx.core as mx
import numpy as np
from mlx_lm.models.gated_delta import compute_g, gated_delta_ops
from r11_chunked_gdn import gated_delta_chunkwise, patched_training_ops


def relative(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        return float("inf")
    return float(np.linalg.norm(a - b) / max(np.linalg.norm(b), 1e-12))


class ChunkedGDNTests(unittest.TestCase):
    def setUp(self):
        self.cpu = mx.stream(mx.cpu)
        self.cpu.__enter__()
        self.rng = [mx.array(key) for key in mx.random.state]
        mx.eval(self.rng)

    def tearDown(self):
        for key, saved in zip(mx.random.state, self.rng, strict=True):
            key[:] = saved
        self.cpu.__exit__(None, None, None)

    def inputs(self, length, decay, beta_scale=1, zero_gate=False):
        mx.random.seed(2026)
        q, k = [mx.random.normal((1, length, 2, 8)) for _ in range(2)]
        q /= mx.sqrt(mx.sum(q * q, axis=-1, keepdims=True) + 1e-6) * math.sqrt(8)
        k /= mx.sqrt(mx.sum(k * k, axis=-1, keepdims=True) + 1e-6)
        v = mx.random.normal((1, length, 4, 6))
        g = mx.exp(-mx.random.uniform(shape=(1, length, 4)) * decay)
        if zero_gate:
            g = mx.where(mx.arange(length)[None, :, None] % 11 == 0, 0, g)
        beta = mx.random.uniform(shape=(1, length, 4)) * beta_scale
        state = mx.random.normal((1, 4, 6, 8)) * 0.3
        args = (q, k, v, g, beta, state)
        mx.eval(args)
        return args

    def assert_equivalent(self, reference, candidate, args):
        def loss(fn):
            def call(*values):
                y, s = fn(*values)
                return mx.mean(y * y) + mx.mean(s * s)

            return call

        expected, actual = reference(*args), candidate(*args)
        argnums = tuple(range(len(args)))
        rg = mx.grad(loss(reference), argnums=argnums)(*args)
        cg = mx.grad(loss(candidate), argnums=argnums)(*args)
        mx.eval(expected, actual, rg, cg)
        for a, b in zip((*actual, *cg), (*expected, *rg), strict=True):
            self.assertLessEqual(relative(a, b), 1e-3)

    def test_output_state_and_all_six_gradients_with_extreme_and_zero_gates(self):
        for length, decay, beta, zero in [
            (7, 0.2, 1, False),
            (64, 0.2, 1, False),
            (96, 0.2, 1, False),
            (128, 0.2, 1, False),
            (96, 4, 1, False),
            (128, 20, 1, False),
            (64, 0.2, 0, False),
            (96, 0.2, 2, False),
            (64, 0.2, 1, True),
        ]:
            with self.subTest(length=length, decay=decay, beta=beta, zero=zero):
                self.assert_equivalent(
                    gated_delta_ops,
                    gated_delta_chunkwise,
                    self.inputs(length, decay, beta, zero),
                )

    def test_gradients_through_actual_gate_parameters_and_underflow(self):
        def make(fn):
            def forward(q, k, v, a, b, A_log, dt_bias, state):
                return fn(q, k, v, compute_g(A_log, a, dt_bias), mx.sigmoid(b), state)

            return forward

        for length, scale in [(64, 0.2), (96, 0.2), (96, 4), (128, 20), (128, 100)]:
            with self.subTest(length=length, scale=scale):
                q, k, v, _, _, state = self.inputs(length, 0.2)
                args = (
                    q,
                    k,
                    v,
                    mx.random.normal((1, length, 4)),
                    mx.random.normal((1, length, 4)),
                    mx.log(mx.ones((4,)) * scale),
                    mx.ones((4,)),
                    state,
                )
                self.assert_equivalent(
                    make(gated_delta_ops), make(gated_delta_chunkwise), args
                )

    def test_default_state_and_narrow_input_contract(self):
        args = self.inputs(7, 0.2)
        expected, actual = gated_delta_ops(*args[:5]), gated_delta_chunkwise(*args[:5])
        mx.eval(expected, actual)
        for a, b in zip(actual, expected, strict=True):
            self.assertLess(relative(a, b), 1e-3)
        for kwargs in [{"mask": mx.ones((1, 7), dtype=mx.bool_)}, {"chunk_size": 32}]:
            with self.assertRaises(ValueError):
                gated_delta_chunkwise(*args, **kwargs)

    def test_patch_falls_back_for_masks_and_restores_after_exception(self):
        import mlx_lm.models.gated_delta as module

        original = module.gated_delta_ops
        args = self.inputs(7, 0.2)
        mask = mx.arange(7)[None, :] < 5
        vector = (*args[:3], mx.repeat(args[3][..., None], 8, axis=-1), *args[4:])
        decode = self.inputs(1, 0.2)
        with (
            self.assertRaisesRegex(RuntimeError, "intentional"),
            patched_training_ops(),
        ):
            self.assertIsNot(module.gated_delta_ops, original)
            for values, selected_mask in [(args, mask), (vector, None), (decode, None)]:
                expected, actual = (
                    original(*values, selected_mask),
                    module.gated_delta_ops(*values, selected_mask),
                )
                mx.eval(expected, actual)
                for a, b in zip(actual, expected, strict=True):
                    self.assertEqual(relative(a, b), 0)
            raise RuntimeError("intentional")
        self.assertIs(module.gated_delta_ops, original)


if __name__ == "__main__":
    unittest.main()
