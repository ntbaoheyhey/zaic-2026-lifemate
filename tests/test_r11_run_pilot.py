import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from r11_mlx_backward_probe import lora_configuration
from r11_run_pilot import attempt_budget, execute

from lifemate.run_io import atomic_json


class AttemptBudgetTests(unittest.TestCase):
    def test_failed_attempt_is_discovered_and_running_attempt_blocks_retry(self):
        with tempfile.TemporaryDirectory(dir=".") as folder:
            root = Path(folder)
            path = root / "attempt-0001/supervisor/run.json"
            record = {
                "job": "pilot-attempt-0001",
                "session": "R",
                "status": "failed",
                "started_at": "2026-11-05T00:00:00+00:00",
                "finished_at": "2026-11-05T00:05:00+00:00",
            }
            atomic_json(path, record)
            config = {
                "updates": 64,
                "accumulation": 2,
                "checkpoint_steps": [32, 64],
                "seed": 2026,
                "peak_lr": 1e-5,
                "wall_seconds": 3500,
            }
            budget, prior = attempt_budget(root, "attempt-0002", config)
            self.assertEqual(budget["planned_seconds"], 3200)
            self.assertEqual(prior, [record])
            atomic_json(path, {**record, "status": "running"})
            with self.assertRaises(ValueError):
                attempt_budget(root, "attempt-0002", config)
            atomic_json(path, {**record, "finished_at": "2026-11-05T01:00:00+00:00"})
            with self.assertRaises(ValueError):
                attempt_budget(root, "attempt-0002", config)


def tiny_model():
    import mlx.core as mx
    from mlx import nn

    class Block(nn.Module):
        def __init__(self):
            super().__init__()
            self.self_attn = nn.Module()
            self.mlp = nn.Module()
            for module, keys in (
                (self.self_attn, ("q_proj", "k_proj", "v_proj", "o_proj")),
                (self.mlp, ("gate_proj", "up_proj", "down_proj")),
            ):
                for name in keys:
                    module[name] = nn.Linear(4, 4, bias=False)

        def __call__(self, x):
            return (
                sum(
                    linear(x)
                    for module in (self.self_attn, self.mlp)
                    for linear in module.values()
                )
                / 7
            )

    class Tiny(nn.Module):
        def __init__(self):
            super().__init__()
            self.language_model = nn.Module()
            self.language_model.model = nn.Module()
            self.language_model.model.layers = [nn.Identity() for _ in range(31)] + [
                Block()
            ]

        @property
        def layers(self):
            return self.language_model.model.layers

        def __call__(self, inputs):
            value = mx.eye(4)[inputs]
            for layer in self.layers:
                value = layer(value)
            return value

    return Tiny()


class PilotExecutionTests(unittest.TestCase):
    def setUp(self):
        import mlx.core as mx

        self.cpu = mx.stream(mx.cpu)
        self.cpu.__enter__()
        self.rng = [mx.array(value) for value in mx.random.state]
        mx.eval(self.rng)
        self.temporary = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.model = tiny_model()

        class Tokenizer:
            def encode(self, text, add_special_tokens=False):
                return [ord(c) - ord("a") for c in text]

        self.tokenizer = Tokenizer()
        self.rows = [
            {
                "id": f"source:{i}",
                "source_id": "source",
                "prompt": "ab",
                "completion": "cd",
                "prompt_tokens": 2,
                "completion_tokens": 2,
                "total_tokens": 4,
            }
            for i in range(2)
        ]
        self.plan = {
            "model": "synthetic",
            "config": {
                "updates": 2,
                "checkpoint_steps": [1, 2],
                "accumulation": 1,
                "seed": 2026,
                "peak_lr": 1e-4,
                "wall_seconds": 30,
            },
        }
        self.provenance = {"lora_config": lora_configuration(1)}

    def tearDown(self):
        import mlx.core as mx

        for current, saved in zip(mx.random.state, self.rng, strict=True):
            current[:] = saved
        self.cpu.__exit__(None, None, None)

    def run_execute(self, rows):
        with patch("mlx_lm.load", return_value=(self.model, self.tokenizer)):
            return execute(
                self.plan,
                rows,
                {"source"},
                self.root / "training",
                self.provenance,
                {"planned_adapter_parameters": 224},
            )

    def test_cpu_runner_reaches_only_fixed_checkpoints_and_preserves_prefix_mode(self):
        progress = self.run_execute(self.rows)
        self.assertEqual(progress["optimizer_steps"], 2)
        self.assertTrue(progress["finished"])
        self.assertTrue(all(not layer.training for layer in self.model.layers[:31]))
        self.assertTrue(self.model.layers[31].training)
        checkpoint = self.root / "training/checkpoints/step-000002/checkpoint.json"
        saved = json.loads(checkpoint.read_text())
        self.assertEqual(saved["provenance"]["caller"], self.provenance)
        self.assertNotIn("best_loss", saved["progress"])

    def test_changed_tokenizer_counts_fail_before_first_optimizer_step(self):
        rows = copy.deepcopy(self.rows)
        rows[1]["prompt"] = "abc"
        with self.assertRaisesRegex(ValueError, "Tokenizer differs"):
            self.run_execute(rows)
        self.assertFalse((self.root / "training/checkpoints").exists())


if __name__ == "__main__":
    unittest.main()
