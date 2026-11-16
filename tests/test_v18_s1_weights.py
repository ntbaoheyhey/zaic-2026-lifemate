"""Exercise the local weight overlay without loading a foundation model."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from v18_s1_weights import apply_weights, digest, interpolate, mlx_tensor


@unittest.skipUnless(importlib.util.find_spec("mlx"), "Optional Apple MLX backend")
class S1WeightsTest(unittest.TestCase):
    def test_transform_matches_official_qwen_sanitizer(self):
        import mlx.core as mx
        from mlx_lm.models.qwen3_5 import Model, TextModel

        weights = {
            "model.language_model.layers.0.linear_attn.conv1d.weight": mx.ones(
                (4, 1, 3), dtype=mx.float16
            ),
            "model.language_model.layers.0.input_layernorm.weight": mx.array(
                [0.1, -0.2], dtype=mx.float16
            ),
            "model.language_model.norm.weight": mx.array([0.3], dtype=mx.float16),
            "model.language_model.layers.0.mlp.down_proj.weight": mx.ones(
                (2, 4), dtype=mx.float16
            ),
        }
        text = SimpleNamespace(args=SimpleNamespace(tie_word_embeddings=True))
        text.sanitize = lambda w: TextModel.sanitize(text, w)
        official = Model.sanitize(SimpleNamespace(language_model=text), dict(weights))
        actual = dict(mlx_tensor(k, v, unsanitized=True) for k, v in weights.items())
        self.assertEqual(set(actual), set(official))
        for key, value in actual.items():
            self.assertTrue(mx.array_equal(value, official[key]).item())

    def test_fp16_base_cast_and_fixed_coefficients(self):
        import mlx.core as mx
        import numpy as np

        base = mx.array([[1.0007, -2.001]], dtype=mx.float32)
        main = mx.array([[2.25, -1.25]], dtype=mx.float16)
        second = mx.array([[0.5, 1.5]], dtype=mx.float16)
        for variant, a, b in [
            ("base", 0, 0),
            ("a050", 0.5, 0),
            ("a070", 0.7, 0),
            ("a085", 0.85, 0),
            ("soup", 0.5, 0.5),
        ]:
            expected = (
                np.array(base).astype(np.float16).astype(np.float32) * (1 - a - b)
                + np.array(main).astype(np.float32) * a
                + np.array(second).astype(np.float32) * b
            ).astype(np.float16)
            np.testing.assert_array_equal(
                np.array(interpolate(base, main, second, variant)), expected
            )
        self.assertIs(interpolate(base, main, None, "identity"), main)
        with self.assertRaises(ValueError):
            interpolate(base[:, :1], main, None, "base")

    def test_streaming_overlay_and_provenance_refusals(self):
        import mlx.core as mx

        class FakeModel:
            def __init__(self, weights):
                self.weights = dict(
                    mlx_tensor(k, v, unsanitized=False) for k, v in weights.items()
                )

            def parameters(self):
                return self.weights

            def load_weights(self, pairs, strict):
                self.weights.update(pairs)

        key = "model.language_model.layers.0.mlp.down_proj.weight"
        main_weights = {key: mx.array([[2, 4]], dtype=mx.float16)}
        base_weights = {key: mx.array([[0, 2]], dtype=mx.bfloat16)}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main_path, base_path = root / "main", root / "base"
            main_path.mkdir()
            base_path.mkdir()
            for path, weights in [(main_path, main_weights), (base_path, base_weights)]:
                mx.save_safetensors(str(path / "model.safetensors"), weights)
            main_run = {
                "base_model": "fixture",
                "base_revision": "revision",
                "files_sha256": {
                    "model.safetensors": digest(main_path / "model.safetensors")
                },
            }
            (main_path / "run.json").write_text(json.dumps(main_run))
            plan = {
                "local_only": True,
                "variant": "a050",
                "base_model": "fixture",
                "base_revision": "revision",
                "main_export_sha256": digest(main_path / "run.json"),
                "base": {
                    "path": str(base_path),
                    "files_sha256": {
                        "model.safetensors": digest(base_path / "model.safetensors")
                    },
                },
            }
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan))
            model = FakeModel(main_weights)
            receipt = apply_weights(model, main_path, plan_path)
            self.assertEqual(receipt["parameters"], 2)
            self.assertEqual(receipt["identity_tensors_verified"], 1)
            self.assertEqual(next(iter(model.weights.values())).tolist(), [[1, 3]])
            # Never apply a second overlay to already changed parameters.
            with self.assertRaisesRegex(ValueError, "Loaded S1 model differs"):
                apply_weights(model, main_path, plan_path)
            plan["base"]["files_sha256"]["model.safetensors"] = "changed"
            plan_path.write_text(json.dumps(plan))
            unchanged = FakeModel(main_weights)
            with self.assertRaisesRegex(ValueError, "provenance changed"):
                apply_weights(unchanged, main_path, plan_path)
            self.assertEqual(next(iter(unchanged.weights.values())).tolist(), [[2, 4]])


if __name__ == "__main__":
    unittest.main()
