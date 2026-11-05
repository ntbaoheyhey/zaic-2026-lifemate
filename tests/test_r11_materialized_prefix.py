import tempfile
import unittest
from pathlib import Path

from completion_loss import exclusive_end_loss
from r11_materialized_prefix import MaterializedPrefixLoss
from r11_mlx_backward_probe import configure_training_mode, lora_configuration
from r11_pilot_trainer import train_pilot
from test_completion_trainer import SyntheticDataset


def tiny_qwen(tied=True):
    from mlx import nn
    from mlx_lm.models.qwen3_5 import TextModel, TextModelArgs
    from mlx_lm.tuner.utils import linear_to_lora_layers

    class Model(nn.Module):
        def __init__(self):
            super().__init__()
            self.language_model = TextModel(
                TextModelArgs(
                    hidden_size=32,
                    intermediate_size=64,
                    num_hidden_layers=32,
                    num_attention_heads=2,
                    num_key_value_heads=1,
                    head_dim=16,
                    vocab_size=32,
                    full_attention_interval=1,
                    tie_word_embeddings=tied,
                    partial_rotary_factor=0.5,
                )
            )

        @property
        def layers(self):
            return self.language_model.layers

        def __call__(self, tokens):
            return self.language_model(tokens)

    model = Model()
    nn.quantize(model, group_size=32, bits=4)
    model.freeze()
    linear_to_lora_layers(model, 1, lora_configuration(1)["lora_parameters"])
    configure_training_mode(model, True)
    return model


class MaterializedPrefixTests(unittest.TestCase):
    def setUp(self):
        import mlx.core as mx

        self.cpu = mx.stream(mx.cpu)
        self.cpu.__enter__()
        self.rng = [mx.array(value) for value in mx.random.state]
        mx.eval(self.rng)
        mx.random.seed(2026)

    def tearDown(self):
        import mlx.core as mx

        for current, saved in zip(mx.random.state, self.rng, strict=True):
            current[:] = saved
        self.cpu.__exit__(None, None, None)

    def test_actual_quantized_attention_gradients_and_updates_match_full_cpu(self):
        import mlx.core as mx
        import numpy as np
        from mlx import nn, optimizers
        from mlx.utils import tree_flatten

        for tied in (True, False):
            with self.subTest(tied=tied):
                model = tiny_qwen(tied)
                prefix = MaterializedPrefixLoss(model)
                batch = mx.array([[1, 2, 3, 4, 5, 6]])
                lengths = mx.array([[3, 6]])
                prefix.prepare(batch)
                (full, count), full_grad = nn.value_and_grad(model, exclusive_end_loss)(
                    model, batch, lengths
                )
                (split, split_count), split_grad = nn.value_and_grad(
                    model, prefix.loss
                )(model, batch, lengths)
                mx.eval(full, split, full_grad, split_grad)
                self.assertEqual(count.item(), split_count.item())
                self.assertAlmostEqual(full.item(), split.item(), places=6)
                a, b = dict(tree_flatten(full_grad)), dict(tree_flatten(split_grad))
                self.assertEqual(a.keys(), b.keys())
                self.assertTrue(any(mx.any(value != 0).item() for value in b.values()))
                for key, value in a.items():
                    np.testing.assert_allclose(
                        np.array(value), np.array(b[key]), rtol=1e-5, atol=1e-6
                    )
                before = {k: np.array(v) for k, v in tree_flatten(model.parameters())}
                optimizer = optimizers.SGD(learning_rate=1e-3)
                optimizer.update(model, split_grad)
                mx.eval(model.parameters())
                changed = [
                    k
                    for k, v in tree_flatten(model.parameters())
                    if not np.array_equal(before[k], np.array(v))
                ]
                self.assertTrue(changed)
                self.assertTrue(all(k in b for k in changed))
                new_batch = mx.array([[6, 5, 4, 3, 2, 1]])
                with self.assertRaisesRegex(ValueError, "exact batch"):
                    prefix.loss(model, new_batch, lengths)
                prefix.prepare(new_batch)
                new_loss, _ = prefix.loss(model, new_batch, lengths)
                reference, _ = exclusive_end_loss(model, new_batch, lengths)
                self.assertAlmostEqual(new_loss.item(), reference.item(), places=6)

    def test_trainable_embedding_and_training_prefix_are_rejected(self):
        import mlx.core as mx

        model = tiny_qwen()
        prefix = MaterializedPrefixLoss(model)
        model.layers[0].train()
        with self.assertRaisesRegex(ValueError, "eval mode"):
            prefix.prepare(mx.array([[1, 2, 3]]))
        model.layers[0].eval()
        model.language_model.model.embed_tokens.unfreeze()
        with self.assertRaisesRegex(ValueError, "only final"):
            prefix.prepare(mx.array([[1, 2, 3]]))

    def test_materialized_training_resume_preserves_exact_adapter_and_prefix(self):
        import mlx.core as mx
        from mlx.utils import tree_flatten

        data = SyntheticDataset(4)
        for row in data.rows:
            row["source_id"] = row["id"]
        options = {
            "provenance": {"scope": "CPU"},
            "updates": 2,
            "checkpoint_steps": [1, 2],
            "accumulation": 1,
            "peak_lr": 1e-4,
            "forward_strategy": "materialized-prefix",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mx.random.seed(2026)
            full = tiny_qwen()
            train_pilot(full, data, checkpoint_dir=root / "full", **options)
            mx.random.seed(2026)
            partial = tiny_qwen()
            train_pilot(
                partial, data, checkpoint_dir=root / "split", stop_after=1, **options
            )
            mx.random.seed(2026)
            resumed = tiny_qwen()
            result = train_pilot(
                resumed,
                data,
                checkpoint_dir=root / "split",
                resume=root / "split/step-000001",
                **options,
            )
            self.assertTrue(result["finished"])
            for (ka, a), (kb, b) in zip(
                tree_flatten(full.parameters()),
                tree_flatten(resumed.parameters()),
                strict=True,
            ):
                self.assertEqual(ka, kb)
                self.assertEqual(a.tolist(), b.tolist())


if __name__ == "__main__":
    unittest.main()
