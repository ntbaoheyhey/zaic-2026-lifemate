import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from r11_pilot_trainer import train_pilot
from test_completion_trainer import SyntheticDataset
from training_checkpoint import load_checkpoint


def model():
    import mlx.core as mx
    from mlx import nn
    from mlx_lm.tuner.lora import LoRALinear

    class Tiny(nn.Module):
        def __init__(self):
            super().__init__()
            self.layers = [
                nn.Linear(4, 4, bias=False),
                LoRALinear(4, 4, r=2, dropout=0.3, scale=2),
            ]
            self.layers[0].weight = mx.arange(16).reshape(4, 4) / 13
            self.layers[0].freeze()
            self.layers[1].linear.weight = mx.arange(16).reshape(4, 4) / 11
            self.layers[1].linear.freeze()
            self.layers[1].lora_a = mx.arange(8).reshape(4, 2) / 9

        def __call__(self, inputs):
            return self.layers[1](self.layers[0](mx.eye(4)[inputs]))

    return Tiny()


class PilotTrainerTests(unittest.TestCase):
    def setUp(self):
        import mlx.core as mx

        self.cpu = mx.stream(mx.cpu)
        self.cpu.__enter__()
        self.rng = [mx.array(key) for key in mx.random.state]
        mx.eval(self.rng)
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.data = SyntheticDataset(9)
        for row in self.data.rows:
            row["source_id"] = row["id"]
        self.options = {
            "provenance": {"scope": "synthetic CPU test"},
            "updates": 3,
            "checkpoint_steps": [1, 3],
            "accumulation": 2,
            "peak_lr": 0.01,
        }

    def tearDown(self):
        import mlx.core as mx

        for current, saved in zip(mx.random.state, self.rng, strict=True):
            current[:] = saved
        self.cpu.__exit__(None, None, None)

    def run_pilot(self, m, directory, **options):
        return train_pilot(
            m,
            self.data,
            checkpoint_dir=Path(self.root.name) / directory,
            **(self.options | options),
        )

    def test_resume_exact_adapter_optimizer_rng_and_frozen_prefix_without_loss_selection(
        self,
    ):
        import mlx.core as mx
        from mlx.utils import tree_flatten

        a, b = model(), model()
        base = mx.array(a.layers[0].weight)
        full = self.run_pilot(a, "full")
        partial = self.run_pilot(b, "split", stop_after=2)
        self.assertEqual(partial["optimizer_steps"], 2)
        c = model()
        mx.random.seed(99)
        resumed = self.run_pilot(
            c, "split", resume=Path(self.root.name) / "split/step-000002"
        )
        self.assertTrue(resumed["finished"])
        self.assertEqual(resumed["cursor"], 6)
        self.assertNotIn("best_loss", resumed)
        self.assertNotIn("best_step", resumed)
        self.assertFalse(c.layers[0].training)
        self.assertTrue(c.layers[1].training)
        for (na, va), (nb, vb) in zip(
            tree_flatten(a.parameters()), tree_flatten(c.parameters()), strict=True
        ):
            self.assertEqual(na, nb)
            self.assertEqual(va.tolist(), vb.tolist())
        self.assertEqual(base.tolist(), c.layers[0].weight.tolist())
        pa = Path(self.root.name) / "full/step-000003"
        pb = Path(self.root.name) / "split/step-000003"
        identity = json.loads((pa / "checkpoint.json").read_text())["provenance"]
        _, ta = load_checkpoint(pa, provenance=identity)
        _, tb = load_checkpoint(pb, provenance=identity)
        for (na, va), (nb, vb) in zip(tree_flatten(ta), tree_flatten(tb), strict=True):
            self.assertEqual(na, nb)
            self.assertEqual(
                va.tolist() if isinstance(va, mx.array) else va,
                vb.tolist() if isinstance(vb, mx.array) else vb,
            )
        self.assertEqual(full["trained_tokens"], resumed["trained_tokens"])

    def test_resume_cannot_extend_fixed_budget_or_change_wall_limit(self):
        self.run_pilot(model(), "split", stop_after=1)
        checkpoint = Path(self.root.name) / "split/step-000001"
        for options in [{"updates": 4, "checkpoint_steps": [1, 4]}, {"seconds": 3500}]:
            with self.assertRaisesRegex(ValueError, "provenance"):
                self.run_pilot(model(), "split", resume=checkpoint, **options)

    def test_wall_limit_stops_before_update_and_does_not_save_partial_checkpoint(self):
        with (
            patch("r11_pilot_trainer.time.monotonic", side_effect=[0, 6]),
            self.assertRaisesRegex(TimeoutError, "wall budget"),
        ):
            self.run_pilot(model(), "timeout", seconds=5)
        self.assertFalse((Path(self.root.name) / "timeout").exists())

    def test_invalid_budget_and_nonfinite_loss_are_not_checkpointed(self):
        with self.assertRaisesRegex(ValueError, "budget"):
            self.run_pilot(model(), "over", updates=10, checkpoint_steps=[10])
        m = model()
        m.layers[1].lora_a *= float("nan")
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            self.run_pilot(m, "nan")
        self.assertFalse((Path(self.root.name) / "nan").exists())


if __name__ == "__main__":
    unittest.main()
