import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from completion_loss import exclusive_end_loss, train_completions


class CompletionLossTests(unittest.TestCase):
    def test_actual_mlx_cpu_loss_excludes_prompt_and_first_padding_target(self):
        import mlx.core as mx
        from mlx import nn

        with mx.stream(mx.cpu):
            batch = mx.array([[0, 1, 2, 3, 0, 0, 0, 0]])
            lengths = mx.array([[2, 4]])
            logits = mx.zeros((1, 7, 4))
            # Poison only prompt and padding predictions; the correct loss
            # cannot change, nor can gradients flow through those positions.
            altered = logits.at[:, [0, 3, 4, 5, 6], 0].add(30)
            loss, count = exclusive_end_loss(lambda x: logits, batch, lengths)
            changed, changed_count = exclusive_end_loss(
                lambda x: altered, batch, lengths
            )
            expected = nn.losses.cross_entropy(logits[:, 1:3], batch[:, 2:4]).mean()
            grad = mx.grad(
                lambda x: exclusive_end_loss(lambda _: x, batch, lengths)[0]
            )(altered)
            mx.eval(loss, count, changed, changed_count, expected, grad)
            self.assertEqual(count.item(), 2)
            self.assertEqual(changed_count.item(), 2)
            self.assertAlmostEqual(loss.item(), expected.item(), places=6)
            self.assertAlmostEqual(changed.item(), expected.item(), places=6)
            self.assertEqual(mx.abs(grad[:, [0, 3, 4, 5, 6]]).sum().item(), 0)
            self.assertGreater(mx.abs(grad[:, 1:3]).sum().item(), 0)

    def test_mixed_lengths_weight_actual_completion_tokens(self):
        import mlx.core as mx
        from mlx import nn

        with mx.stream(mx.cpu):
            batch = mx.array([[0, 1, 2, 3, 0, 0], [0, 1, 2, 3, 1, 0]])
            lengths = mx.array([[2, 4], [3, 5]])
            logits = mx.arange(40, dtype=mx.float32).reshape(2, 5, 4) / 7
            actual, count = exclusive_end_loss(lambda _: logits, batch, lengths)
            ce = nn.losses.cross_entropy(logits, batch[:, 1:])
            expected = (ce[0, 1:3].sum() + ce[1, 2:4].sum()) / 4
            mx.eval(actual, expected, count)
            self.assertEqual(count.item(), 4)
            self.assertAlmostEqual(actual.item(), expected.item(), places=6)

    def test_training_wrapper_always_supplies_custom_loss(self):
        with patch("mlx_lm.tuner.trainer.train") as train:
            train_completions(model="synthetic", optimizer=None, train_dataset=[])
            self.assertIs(train.call_args.kwargs["loss"], exclusive_end_loss)
            with self.assertRaisesRegex(ValueError, "exclusive_end_loss"):
                train_completions(loss=lambda: None)
