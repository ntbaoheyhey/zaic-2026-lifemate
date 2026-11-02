import json
import math
import random
import sys
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from completion_loss import exclusive_end_loss
from completion_trainer import evaluate_completions, learning_rate, train_epoch
from training_checkpoint import load_checkpoint


class SyntheticDataset:
    def __init__(self, count=9, prefix="train"):
        self.rows = [
            {
                "id": f"{prefix}-{index}",
                "tokens": [0, 1, 2, 3][: 3 + index % 2],
                "offset": 2,
            }
            for index in range(count)
        ]

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        return self.rows[index]

    def process(self, row):
        return row["tokens"], row["offset"]


def synthetic_model(dropout=0.0):
    import mlx.core as mx
    from mlx import nn

    class TinyModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.weight = mx.arange(16, dtype=mx.float32).reshape(4, 4) / 13
            self.dropout = nn.Dropout(dropout)

        def __call__(self, inputs):
            return self.dropout(self.weight[inputs])

    return TinyModel()


class CompletionTrainerTests(unittest.TestCase):
    def setUp(self):
        import mlx.core as mx

        self.cpu = mx.stream(mx.cpu)
        self.cpu.__enter__()
        self.rng = [mx.array(key) for key in mx.random.state]
        mx.eval(self.rng)
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.train = SyntheticDataset()
        self.heldout = SyntheticDataset(2, "heldout")
        self.options = {
            "provenance": {"source": "synthetic-cpu-only", "data": "synthetic-v1"},
            "accumulation": 2,
            "checkpoint_every": 2,
            "patience": 10,
            "peak_lr": 0.01,
        }

    def tearDown(self):
        import mlx.core as mx

        for current, saved in zip(mx.random.state, self.rng, strict=True):
            current[:] = saved
        self.cpu.__exit__(None, None, None)

    def run_epoch(self, model, directory="run", **kwargs):
        return train_epoch(
            model,
            self.train,
            self.heldout,
            checkpoint_dir=Path(self.root.name) / directory,
            **(self.options | kwargs),
        )

    def assert_tree_equal(self, actual, expected):
        import mlx.core as mx

        self.assertIs(type(actual), type(expected))
        if isinstance(actual, mx.array):
            self.assertEqual(actual.dtype, expected.dtype)
            self.assertEqual(actual.shape, expected.shape)
            self.assertEqual(actual.tolist(), expected.tolist())
        elif isinstance(actual, dict):
            self.assertEqual(actual.keys(), expected.keys())
            for key in actual:
                self.assert_tree_equal(actual[key], expected[key])
        elif isinstance(actual, (list, tuple)):
            self.assertEqual(len(actual), len(expected))
            for a, b in zip(actual, expected, strict=True):
                self.assert_tree_equal(a, b)
        else:
            self.assertEqual(actual, expected)

    def test_dropout_resume_matches_uninterrupted_weights_optimizer_rng_and_history(
        self,
    ):
        import mlx.core as mx

        full_model = synthetic_model(0.3)
        full_updates = []
        full = self.run_epoch(full_model, "full", on_update=full_updates.append)
        interrupted_updates = []
        partial = self.run_epoch(
            synthetic_model(0.3),
            "split",
            stop_after=3,
            on_update=interrupted_updates.append,
        )
        self.assertFalse(partial["finished"])
        self.assertEqual([x["step"] for x in partial["evaluation_history"]], [2])
        resumed_model = synthetic_model(0.3)
        resumed_model.weight = resumed_model.weight + 5
        mx.random.seed(999)
        mx.eval(mx.random.uniform(shape=(100,)))
        resumed = self.run_epoch(
            resumed_model,
            "split",
            resume=Path(self.root.name) / "split/step-000003",
            on_update=interrupted_updates.append,
        )
        self.assertEqual(resumed, full)
        self.assertEqual(interrupted_updates, full_updates)
        self.assert_tree_equal(resumed_model.parameters(), full_model.parameters())
        self.assertEqual([x["step"] for x in full["evaluation_history"]], [2, 4, 5])
        full_path = Path(self.root.name) / "full/step-000005"
        identity = json.loads((full_path / "checkpoint.json").read_text())["provenance"]
        _, expected = load_checkpoint(full_path, provenance=identity)
        _, actual = load_checkpoint(
            Path(self.root.name) / "split/step-000005", provenance=identity
        )
        self.assert_tree_equal(actual, expected)

    def test_accumulation_and_final_short_group_match_manual_adam(self):
        import mlx.core as mx
        from mlx import nn, optimizers

        self.train = SyntheticDataset(5)
        model, reference = synthetic_model(), synthetic_model()
        updates = []
        result = self.run_epoch(model, on_update=updates.append)
        order = list(range(5))
        random.Random(42).shuffle(order)
        optimizer = optimizers.Adam(learning_rate=0.01)
        grad_fn = nn.value_and_grad(reference, exclusive_end_loss)
        for step, start in enumerate(range(0, 5, 2)):
            group = order[start : start + 2]
            gradients = []
            for index in group:
                tokens, offset = self.train.process(self.train[index])
                _, grad = grad_fn(
                    reference, mx.array([tokens]), mx.array([[offset, len(tokens)]])
                )
                gradients.append(grad["weight"])
            optimizer.learning_rate = learning_rate(step, 3, 0.01)
            optimizer.update(reference, {"weight": sum(gradients) / len(group)})
            mx.eval(reference.parameters(), optimizer.state)
        self.assert_tree_equal(model.parameters(), reference.parameters())
        self.assertEqual([u["microbatches"] for u in updates], [2, 2, 1])
        self.assertEqual(result["cursor"], 5)
        self.assertEqual(result["optimizer_steps"], 3)
        self.assertEqual(result["trained_tokens"], 7)

    def test_evaluation_weights_completion_tokens_and_restores_mode(self):
        import mlx.core as mx
        from mlx import nn

        model = synthetic_model(0.9)
        model.train()
        actual = evaluate_completions(model, self.heldout)
        self.assertTrue(model.training)
        self.assertTrue(model.dropout.training)
        losses = []
        for row in self.heldout.rows:
            tokens = mx.array(row["tokens"])
            losses.append(
                nn.losses.cross_entropy(
                    model.weight[tokens[row["offset"] - 1 : -1]],
                    tokens[row["offset"] :],
                ).sum()
            )
        self.assertAlmostEqual(actual, (sum(losses) / 3).item(), places=6)
        model.eval()
        self.assertEqual(evaluate_completions(model, self.heldout), actual)
        self.assertFalse(model.training)

    def test_invalid_or_nonfinite_evaluation_restores_training_mode(self):
        import mlx.core as mx

        model = synthetic_model()
        self.heldout.rows[0]["offset"] = 0
        with self.assertRaisesRegex(ValueError, "completion"):
            evaluate_completions(model, self.heldout)
        self.assertTrue(model.training)
        self.heldout.rows[0]["offset"] = 2
        model.weight = mx.full((4, 4), math.nan)
        with self.assertRaisesRegex(ValueError, "Nonfinite heldout"):
            evaluate_completions(model, self.heldout)
        self.assertTrue(model.training)
        with self.assertRaisesRegex(ValueError, "Nonempty"):
            evaluate_completions(model, SyntheticDataset(0))

    def test_early_stopping_and_finished_resume_do_not_update_again(self):
        with patch("completion_trainer.evaluate_completions", side_effect=[3, 4, 5]):
            progress = self.run_epoch(synthetic_model(), checkpoint_every=1, patience=2)
        self.assertTrue(progress["finished"])
        self.assertEqual(progress["cursor"], 6)
        self.assertEqual(progress["best_step"], 1)
        self.assertEqual(progress["stale_evaluations"], 2)
        callback = Mock()
        with patch("completion_trainer.evaluate_completions") as evaluate:
            resumed = self.run_epoch(
                synthetic_model(),
                checkpoint_every=1,
                patience=2,
                resume=Path(self.root.name) / "run/step-000003",
                on_update=callback,
            )
        self.assertEqual(resumed, progress)
        evaluate.assert_not_called()
        callback.assert_not_called()

    def test_resume_rejects_changed_provenance_config_and_example_order(self):
        self.run_epoch(synthetic_model(), stop_after=1)
        resume = Path(self.root.name) / "run/step-000001"
        for kwargs in ({"provenance": {"data": "changed"}}, {"accumulation": 3}):
            with (
                self.subTest(kwargs=kwargs),
                self.assertRaisesRegex(ValueError, "provenance"),
            ):
                self.run_epoch(synthetic_model(), resume=resume, **kwargs)
        self.train.rows.reverse()
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.run_epoch(synthetic_model(), resume=resume)

    def test_resume_rejects_cursor_inconsistent_with_optimizer_boundary(self):
        self.run_epoch(synthetic_model(), stop_after=1)
        resume = Path(self.root.name) / "run/step-000001"
        manifest = resume / "checkpoint.json"
        value = json.loads(manifest.read_text())
        value["progress"]["cursor"] = 3
        manifest.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "optimizer boundary"):
            self.run_epoch(synthetic_model(), resume=resume)

    def test_invalid_inputs_and_nonfinite_training_never_publish_checkpoint(self):
        import mlx.core as mx

        for kwargs in (
            {"accumulation": True},
            {"checkpoint_every": 0},
            {"patience": -1},
            {"peak_lr": math.inf},
            {"stop_after": 0},
            {"provenance": {}},
            {"provenance": "not-a-mapping"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.run_epoch(synthetic_model(), **kwargs)
        self.train.rows[1]["id"] = self.train.rows[0]["id"]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.run_epoch(synthetic_model())
        self.train = SyntheticDataset(0)
        with self.assertRaisesRegex(ValueError, "nonempty"):
            self.run_epoch(synthetic_model())
        self.train = SyntheticDataset()
        model = synthetic_model()
        model.weight = mx.full((4, 4), math.nan)
        with self.assertRaisesRegex(ValueError, "Nonfinite training"):
            self.run_epoch(model)
        self.assertEqual(list(Path(self.root.name).iterdir()), [])

    def test_schedule_warmup_cosine_and_boundaries(self):
        rates = [learning_rate(step, 100, 0.01) for step in range(100)]
        self.assertAlmostEqual(rates[0], 0.002)
        self.assertEqual(rates[4:6], [0.01, 0.01])
        self.assertEqual(rates[-1], 0.0)
        self.assertTrue(all(a >= b for a, b in pairwise(rates[5:])))
        self.assertEqual(learning_rate(0, 1, 0.01), 0.01)
        for step, total in ((-1, 10), (10, 10), (0, 0)):
            with self.assertRaises(ValueError):
                learning_rate(step, total)


if __name__ == "__main__":
    unittest.main()
