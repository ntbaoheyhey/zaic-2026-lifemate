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


def synthetic_lora_model():
    import mlx.core as mx
    from mlx import nn
    from mlx_lm.tuner.lora import LoRALinear

    class TinyLoRAModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.projection = LoRALinear(4, 4, r=2, dropout=0.3, scale=2)
            self.projection.linear.weight = mx.arange(16).reshape(4, 4) / 13
            self.projection.linear.freeze()
            self.projection.lora_a = mx.arange(8).reshape(4, 2) / 11

        def __call__(self, inputs):
            return self.projection(mx.eye(4)[inputs])

    return TinyLoRAModel()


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

    def test_lora_resume_preserves_frozen_base_and_restores_only_adapters(self):
        import mlx.core as mx
        from mlx.utils import tree_flatten

        full_model = synthetic_lora_model()
        base = mx.array(full_model.projection.linear.weight)
        initial_adapter = mx.array(full_model.projection.lora_b)
        mx.eval(base, initial_adapter)
        full = self.run_epoch(full_model, "full-lora")
        self.run_epoch(synthetic_lora_model(), "split-lora", stop_after=3)
        resume = Path(self.root.name) / "split-lora/step-000003"
        identity = json.loads((resume / "checkpoint.json").read_text())["provenance"]
        _, trees = load_checkpoint(resume, provenance=identity)
        self.assertEqual(
            {key for key, _ in tree_flatten(trees["adapter"])},
            {"projection.lora_a", "projection.lora_b"},
        )
        resumed_model = synthetic_lora_model()
        resumed_model.projection.lora_a += 7
        resumed_model.projection.lora_b += 9
        resumed = self.run_epoch(resumed_model, "split-lora", resume=resume)
        self.assertEqual(resumed, full)
        self.assert_tree_equal(resumed_model.parameters(), full_model.parameters())
        self.assert_tree_equal(full_model.projection.linear.weight, base)
        self.assertGreater(
            mx.abs(full_model.projection.lora_b - initial_adapter).sum().item(), 0
        )
        _, expected = load_checkpoint(
            Path(self.root.name) / "full-lora/step-000005", provenance=identity
        )
        _, actual = load_checkpoint(
            Path(self.root.name) / "split-lora/step-000005", provenance=identity
        )
        self.assert_tree_equal(actual, expected)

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

    def test_resumed_early_stopping_keeps_patience_and_best_checkpoint(self):
        self.train = SyntheticDataset(20)
        options = {"checkpoint_every": 1, "patience": 2}
        # Improvement at step 3 must reset patience; a tie at step 4 is stale.
        losses = [3, 4, 2, 2, 5]
        with patch("completion_trainer.evaluate_completions", side_effect=losses):
            full = self.run_epoch(synthetic_model(0.3), "full-early", **options)
        with patch("completion_trainer.evaluate_completions", side_effect=losses[:4]):
            partial = self.run_epoch(
                synthetic_model(0.3), "split-early", stop_after=4, **options
            )
        self.assertFalse(partial["finished"])
        self.assertEqual(partial["stale_evaluations"], 1)
        best = Path(self.root.name) / "split-early/step-000003"
        best_before = {p.name: p.read_bytes() for p in best.iterdir()}
        with patch("completion_trainer.evaluate_completions", side_effect=losses[4:]):
            resumed = self.run_epoch(
                synthetic_model(0.3),
                "split-early",
                resume=Path(self.root.name) / "split-early/step-000004",
                **options,
            )
        self.assertEqual(resumed, full)
        self.assertTrue(resumed["finished"])
        self.assertEqual(resumed["optimizer_steps"], 5)
        self.assertEqual(resumed["best_step"], 3)
        self.assertEqual(resumed["best_loss"], 2)
        self.assertEqual(best_before, {p.name: p.read_bytes() for p in best.iterdir()})
        identity = json.loads((best / "checkpoint.json").read_text())["provenance"]
        _, expected = load_checkpoint(
            Path(self.root.name) / "full-early/step-000005", provenance=identity
        )
        _, actual = load_checkpoint(
            Path(self.root.name) / "split-early/step-000005", provenance=identity
        )
        self.assert_tree_equal(actual, expected)

    def test_training_and_heldout_overlap_fails_before_processing_or_update(self):
        for overlap in ("id", "source_id"):
            with self.subTest(overlap=overlap):
                self.train, self.heldout = (
                    SyntheticDataset(),
                    SyntheticDataset(2, "heldout"),
                )
                if overlap == "source_id":
                    for dataset in (self.train, self.heldout):
                        for row in dataset.rows:
                            row["source_id"] = row["id"]
                self.heldout.rows[0][overlap] = self.train.rows[0][overlap]
                model = synthetic_model()
                with (
                    patch.object(self.train, "process") as process,
                    patch.object(model, "update") as update,
                    self.assertRaisesRegex(ValueError, "overlap"),
                ):
                    self.run_epoch(model)
                process.assert_not_called()
                update.assert_not_called()
        self.assertEqual(list(Path(self.root.name).iterdir()), [])

    def test_resume_rejects_changed_source_membership(self):
        for dataset in (self.train, self.heldout):
            for row in dataset.rows:
                row["source_id"] = row["id"]
        self.run_epoch(synthetic_model(), stop_after=1)
        self.train.rows[0]["source_id"] = "changed-train-source"
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.run_epoch(
                synthetic_model(), resume=Path(self.root.name) / "run/step-000001"
            )

    def test_multiple_examples_per_source_stay_in_their_partition(self):
        for name, dataset in (("train", self.train), ("heldout", self.heldout)):
            for row in dataset.rows:
                row["source_id"] = f"synthetic-{name}-source"
        result = self.run_epoch(synthetic_model())
        self.assertTrue(result["finished"])
        self.assertEqual(result["cursor"], len(self.train))

    def test_missing_or_invalid_ids_fail_before_training(self):
        for key, value, message in (
            ("id", None, "example IDs"),
            ("id", "", "example IDs"),
            ("id", 4, "example IDs"),
            ("source_id", "one-source", "Complete source IDs"),
            ("source_id", "", "Complete source IDs"),
            ("source_id", 4, "Complete source IDs"),
        ):
            self.train = SyntheticDataset()
            self.train.rows[0][key] = value
            with (
                self.subTest(key=key, value=value),
                self.assertRaisesRegex(ValueError, message),
            ):
                self.run_epoch(synthetic_model())
        self.assertEqual(list(Path(self.root.name).iterdir()), [])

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
