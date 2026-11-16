"""Synthetic CPU observers/continuations; not CUDA or foundation evidence."""

import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from multi_epoch_cuda import train_epochs
from v13_cuda_readiness import (
    capture_initial,
    compare_checkpoints,
    frozen_fingerprint,
    initial_parity,
    observed_run,
    plan_for,
    reset_initial,
)


class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(7, 4)
        self.embedding.weight.requires_grad_(False)
        self.dropout = torch.nn.Dropout(0.05)
        self.head = torch.nn.Linear(4, 7)
        self.register_buffer("fixed", torch.ones(1))

    def forward(self, input_ids, use_cache, logits_to_keep):
        hidden = self.dropout(self.embedding(input_ids))
        return SimpleNamespace(logits=self.head(hidden[:, -logits_to_keep:]))


class ReadinessTorchTests(unittest.TestCase):
    def setUp(self):
        self.threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, self.threads)
        torch.manual_seed(2026)
        random.seed(2026)
        self.model = Tiny()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = [
            {"id": "random-a", "tokens": [0, 2, 1, 4, 3], "offset": 3},
            {"id": "random-b", "tokens": [1, 5, 2, 6, 3, 4, 2], "offset": 1},
        ]
        self.examples = [(r["tokens"], r["offset"]) for r in self.rows]
        self.pins = {k: c * 64 for k, c in zip(("data", "code", "render"), "abc")}

    def run_core(self, path, reduction="sequence_mean", epochs=1, **kwargs):
        return observed_run(
            self.model,
            self.examples,
            plan_for(self.rows, epochs, self.pins),
            self.root / path,
            provenance={"test": "artificial CPU only"},
            reduction=reduction,
            device="cpu",
            dtype=torch.float16,
            **kwargs,
        )

    def test_cpu2_success_and_nonfinite_rejection(self):
        good = self.run_core("success")
        self.assertTrue(good["core"]["finished"])
        self.assertGreater(good["observations"]["changed_adapter_tensors"], 0)
        self.assertEqual(good["observations"]["scaler_skips"], 0)
        self.model.head.weight.register_hook(lambda g: g * float("inf"))
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            self.run_core("bad")
        record = json.loads((self.root / "bad/observations-initial.json").read_text())
        self.assertEqual(record["changed_adapter_tensors"], 0)
        self.assertIn("error", record)

    def test_exact_continuation_both_reductions(self):
        initial = capture_initial(self.model)
        for reduction in ("sequence_mean", "token_mean"):
            reset_initial(self.model, initial)
            self.run_core(reduction + "-full", reduction, epochs=2)
            reset_initial(self.model, initial)
            path = reduction + "-resume"
            self.run_core(path, reduction, epochs=2, stop_after=1)
            reset_initial(self.model, initial)
            self.run_core(
                path, reduction, epochs=2, resume=self.root / path / "attempt-000001"
            )
            checks = compare_checkpoints(
                self.root / (reduction + "-full") / "attempt-000002",
                self.root / path / "attempt-000002",
            )
            self.assertTrue(all(checks.values()))

    def test_observers_preserve_unobserved_core_state(self):
        from v13_cuda_readiness import exact_equal

        initial = capture_initial(self.model)
        for reduction in ("sequence_mean", "token_mean"):
            reset_initial(self.model, initial)
            self.run_core(reduction + "-observed", reduction)
            reset_initial(self.model, initial)
            plain = self.root / (reduction + "-plain")
            train_epochs(
                self.model,
                self.examples,
                plan_for(self.rows, 1, self.pins),
                output=plain,
                checkpoint_attempts=[0, 1],
                provenance={"test": "artificial CPU only"},
                loss_reduction=reduction,
                device="cpu",
                dtype=torch.float16,
                scaler=torch.amp.GradScaler("cpu", init_scale=128),
            )
            states = [
                torch.load(p / "attempt-000001/state.pt", weights_only=True)
                for p in (plain, self.root / (reduction + "-observed"))
            ]
            self.assertTrue(exact_equal(*states))

    def test_parity_restores_dropout_and_rng(self):
        initial = capture_initial(self.model)
        result = initial_parity(self.model, self.examples, "cpu", torch.float16)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(r["relative_difference"] == 0 for r in result))
        self.assertEqual(self.model.dropout.p, 0.05)
        self.assertTrue(
            torch.equal(capture_initial(self.model)["torch_rng"], initial["torch_rng"])
        )

    def test_frozen_quantization_metadata_is_hashed(self):
        class QuantState:
            def __init__(self):
                self.values = torch.ones(2)

            def as_dict(self, packed=False):
                return {"absmax": self.values, "dtype": torch.float16, "shape": (7, 4)}

        self.model.embedding.weight.quant_state = QuantState()
        before = frozen_fingerprint(self.model)
        self.model.embedding.weight.quant_state.values[0] = 2
        self.assertNotEqual(before, frozen_fingerprint(self.model))

    def test_mutated_checkpoint_fails_integrity(self):
        self.run_core("first")
        path = self.root / "first/attempt-000001/state.pt"
        with path.open("ab") as handle:
            handle.write(b"changed")
        with self.assertRaisesRegex(ValueError, "integrity"):
            compare_checkpoints(path.parent, path.parent)


if __name__ == "__main__":
    unittest.main()
