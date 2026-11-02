import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from training_checkpoint import load_checkpoint, save_checkpoint


class TrainingCheckpointTests(unittest.TestCase):
    def progress(self):
        return {
            "optimizer_steps": 2,
            "epoch": 0,
            "cursor": 2,
            "pending_microbatches": 0,
            "example_order": [2, 0, 3, 1],
            "best_loss": None,
            "stale_evaluations": 0,
        }

    def trees(self, mx):
        return {
            "adapter": {"weight": mx.array([1, 2], dtype=mx.bfloat16)},
            "optimizer": {"step": mx.array(2), "moments": (mx.zeros(2), [])},
            "mlx_rng": [mx.array([3, 4], dtype=mx.uint32)],
            "host_rng": random.Random(9).getstate(),
        }

    def test_typed_tree_and_bfloat16_roundtrip(self):
        import mlx.core as mx

        with tempfile.TemporaryDirectory() as root, mx.stream(mx.cpu):
            path = Path(root) / "step-2"
            trees = self.trees(mx)
            save_checkpoint(
                path,
                provenance={"config": "pinned"},
                progress=self.progress(),
                trees=trees,
            )
            progress, restored = load_checkpoint(path, provenance={"config": "pinned"})
            self.assertEqual(progress, self.progress())
            self.assertEqual(restored["adapter"]["weight"].dtype, mx.bfloat16)
            self.assertEqual(restored["adapter"]["weight"].tolist(), [1, 2])
            self.assertIsInstance(restored["optimizer"]["moments"], tuple)
            rng = random.Random()
            rng.setstate(restored["host_rng"])
            self.assertEqual(rng.random(), random.Random(9).random())

    def test_stochastic_adam_cpu_resume_matches_uninterrupted(self):
        import mlx.core as mx
        from mlx import optimizers

        with tempfile.TemporaryDirectory() as root, mx.stream(mx.cpu):
            rng = random.Random(31)
            key = mx.random.key(71)
            parameters = {"weight": mx.array([0.5, -0.25])}
            optimizer = optimizers.Adam(learning_rate=0.01)

            def advance(parameters, optimizer, key, rng, indices):
                for index in indices:
                    key, noise_key = mx.random.split(key)
                    noise = mx.random.normal((2,), key=noise_key)
                    gradient = parameters["weight"] * (index + 1) + noise * rng.random()
                    parameters = optimizer.apply_gradients(
                        {"weight": gradient}, parameters
                    )
                    mx.eval(parameters, optimizer.state, key)
                return parameters, key

            order = self.progress()["example_order"]
            parameters, key = advance(parameters, optimizer, key, rng, order[:2])
            path = Path(root) / "step-2"
            save_checkpoint(
                path,
                provenance={"config": "synthetic-cpu-adam"},
                progress=self.progress(),
                trees={
                    "adapter": parameters,
                    "optimizer": optimizer.state,
                    "mlx_rng": key,
                    "host_rng": rng.getstate(),
                },
            )
            expected, expected_key = advance(parameters, optimizer, key, rng, order[2:])
            progress, restored = load_checkpoint(
                path, provenance={"config": "synthetic-cpu-adam"}
            )
            resumed_optimizer = optimizers.Adam(learning_rate=0.01)
            resumed_optimizer.state = restored["optimizer"]
            resumed_rng = random.Random()
            resumed_rng.setstate(restored["host_rng"])
            actual, actual_key = advance(
                restored["adapter"],
                resumed_optimizer,
                restored["mlx_rng"],
                resumed_rng,
                progress["example_order"][progress["cursor"] :],
            )
            self.assertEqual(actual["weight"].tolist(), expected["weight"].tolist())
            self.assertEqual(actual_key.tolist(), expected_key.tolist())
            self.assertEqual(resumed_rng.random(), rng.random())
            self.assertEqual(resumed_optimizer.state["step"].item(), 4)

    def test_reject_overwrite_wrong_provenance_and_corrupt_tensor(self):
        import mlx.core as mx

        with tempfile.TemporaryDirectory() as root, mx.stream(mx.cpu):
            path = Path(root) / "step-2"
            kwargs = {
                "provenance": {"data": "original"},
                "progress": self.progress(),
                "trees": self.trees(mx),
            }
            save_checkpoint(path, **kwargs)
            with self.assertRaises(FileExistsError):
                save_checkpoint(path, **kwargs)
            with self.assertRaisesRegex(ValueError, "provenance"):
                load_checkpoint(path, provenance={"data": "changed"})
            with (path / "state.safetensors").open("ab") as stream:
                stream.write(b"corrupt")
            with self.assertRaisesRegex(ValueError, "integrity"):
                load_checkpoint(path, provenance=kwargs["provenance"])

    def test_partial_accumulation_and_invalid_cursor_fail_before_publish(self):
        import mlx.core as mx

        with tempfile.TemporaryDirectory() as root, mx.stream(mx.cpu):
            path = Path(root) / "bad"
            for change in (
                {"pending_microbatches": 1},
                {"cursor": 5},
                {"example_order": [1, 1]},
                {"optimizer_steps": True},
            ):
                progress = {**self.progress(), **change}
                with self.subTest(change=change), self.assertRaises(ValueError):
                    save_checkpoint(
                        path,
                        provenance={"p": 1},
                        progress=progress,
                        trees=self.trees(mx),
                    )
                self.assertFalse(path.exists())

    def test_failed_write_never_publishes_partial_checkpoint(self):
        import mlx.core as mx

        with tempfile.TemporaryDirectory() as root, mx.stream(mx.cpu):
            path = Path(root) / "step-2"
            with (
                patch("mlx.core.save_safetensors", side_effect=OSError("disk full")),
                self.assertRaisesRegex(OSError, "disk full"),
            ):
                save_checkpoint(
                    path,
                    provenance={"p": 1},
                    progress=self.progress(),
                    trees=self.trees(mx),
                )
            self.assertFalse(path.exists())
            self.assertEqual(list(Path(root).glob(".step-2-*")), [])


if __name__ == "__main__":
    unittest.main()
