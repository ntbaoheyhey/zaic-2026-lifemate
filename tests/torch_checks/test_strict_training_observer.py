"""Artificial tensors only; no foundation load or training-corpus access."""

import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from multi_epoch_cuda import train_epochs
from multi_epoch_plan import build_plan
from strict_training_observer import train_strict
from v13_cuda_readiness import capture_initial, exact_equal, reset_initial


class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(7, 4)
        self.embedding.weight.requires_grad_(False)
        self.dropout = torch.nn.Dropout(0.05)
        self.head = torch.nn.Linear(4, 7)

    def forward(self, input_ids, use_cache, logits_to_keep):
        hidden = self.dropout(self.embedding(input_ids))
        return SimpleNamespace(logits=self.head(hidden[:, -logits_to_keep:]))


class StrictObserverTests(unittest.TestCase):
    def setUp(self):
        threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, threads)
        torch.manual_seed(2026)
        random.seed(2026)
        self.model = Tiny()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.examples = [([0, 2, 1, 3], 2), ([1, 2, 5, 6, 4], 1), ([3, 2, 1], 2)]
        self.plan = build_plan(
            [{"id": str(i), "source_id": "artificial"} for i in range(3)],
            epochs=1,
            accumulation=2,
            seed=2026,
            peak_lr=1e-4,
            pins={k: c * 64 for k, c in zip(("data", "code", "render"), "abc")},
        )

    def run_observed(self, name, reduction="sequence_mean"):
        return train_strict(
            self.model,
            self.examples,
            self.plan,
            output=self.root / name,
            provenance={"scope": "synthetic CPU only"},
            loss_reduction=reduction,
            device="cpu",
            dtype=torch.float16,
        )

    def audit(self, name):
        return json.loads((self.root / name / "strict-audit.json").read_text())

    def test_both_reductions_exact_states_rng_journal_and_final_partial_group(self):
        initial = capture_initial(self.model)
        for reduction in ["sequence_mean", "token_mean"]:
            reset_initial(self.model, initial)
            observed = self.run_observed(reduction, reduction)
            reset_initial(self.model, initial)
            plain = self.root / (reduction + "-plain")
            result = train_epochs(
                self.model,
                self.examples,
                self.plan,
                output=plain,
                provenance={"scope": "synthetic CPU only"},
                checkpoint_attempts=[0, 2],
                loss_reduction=reduction,
                device="cpu",
                dtype=torch.float16,
                scaler=torch.amp.GradScaler("cpu", init_scale=128),
            )
            states = [
                torch.load(p / "attempt-000002/state.pt", weights_only=True)
                for p in [plain, self.root / reduction]
            ]
            self.assertTrue(exact_equal(*states))
            self.assertEqual(result, observed["core"])
            self.assertEqual(len(result["journal"][-1]["pair_ids"]), 1)
            self.assertEqual(observed["audit"]["applied"], 2)
            self.assertTrue(observed["audit"]["valid"])
            self.assertFalse((self.root / reduction / "attempt-000001").exists())

    def test_nonfinite_gradient_aborts_before_mutation_and_persists_attempt(self):
        initial = capture_initial(self.model)
        self.model.head.weight.register_hook(lambda g: g * float("inf"))
        with self.assertRaisesRegex(ValueError, "nonfinite gradient"):
            self.run_observed("bad-gradient")
        audit = self.audit("bad-gradient")
        self.assertEqual(
            (audit["attempted"], audit["applied"], audit["skipped"]), (1, 0, 0)
        )
        self.assertEqual(audit["core_journal_completed"], 0)
        self.assertEqual(audit["changed_trainable_tensors"], 0)
        self.assertTrue(
            exact_equal(initial["trainable"], capture_initial(self.model)["trainable"])
        )
        self.assertFalse(audit["resume_allowed"])

    def test_nonfinite_loss_aborts_before_backward_or_optimizer(self):
        import multi_epoch_cuda as core

        raw = core.completion_loss

        def nonfinite(*args):
            loss, count = raw(*args)
            return loss * float("inf"), count

        with (
            patch.object(core, "completion_loss", nonfinite),
            self.assertRaisesRegex(ValueError, "Nonfinite completion loss"),
        ):
            self.run_observed("bad-loss")
        audit = self.audit("bad-loss")
        self.assertEqual(
            (audit["attempted"], audit["applied"], audit["skipped"]), (1, 0, 0)
        )
        self.assertEqual(audit["changed_trainable_tensors"], 0)
        self.assertIsNone(audit["failed_attempt"]["losses"][0]["loss"])

    def test_real_scaler_skip_is_counted_and_stops_before_next_group(self):
        base_step = torch.amp.GradScaler.step

        def force_scaler_skip(scaler, optimizer, *args, **kwargs):
            # Inject overflow into the actual scaler state after the observer's
            # finite-gradient gate. GradScaler itself skips the optimizer step.
            state = scaler._per_optimizer_states[id(optimizer)]
            for found_inf in state["found_inf_per_device"].values():
                found_inf.fill_(1)
            return base_step(scaler, optimizer, *args, **kwargs)

        with (
            patch.object(torch.amp.GradScaler, "step", force_scaler_skip),
            self.assertRaisesRegex(ValueError, "AMP skipped"),
        ):
            self.run_observed("skip")
        audit = self.audit("skip")
        self.assertEqual(
            (audit["attempted"], audit["applied"], audit["skipped"]), (1, 0, 1)
        )
        self.assertEqual(audit["changed_trainable_tensors"], 0)
        self.assertEqual(audit["core_journal_completed"], 0)
        self.assertEqual(audit["failed_attempt"]["scale_after"], 64)

    def test_missing_gradient_and_existing_output_refuse(self):
        self.model.unused = torch.nn.Parameter(torch.ones(1))
        with self.assertRaisesRegex(ValueError, "Missing trainable gradient"):
            self.run_observed("missing")
        audit = self.audit("missing")
        self.assertEqual(audit["changed_trainable_tensors"], 0)
        self.assertEqual(audit["attempted"], 1)
        with self.assertRaises(FileExistsError):
            self.run_observed("missing")

    def test_zero_gradients_and_unchanged_adapters_are_valid(self):
        for parameter in self.model.parameters():
            if parameter.requires_grad:
                parameter.register_hook(lambda g: g * 0)
        result = self.run_observed("zero-gradient")
        self.assertTrue(result["audit"]["valid"])
        self.assertEqual(result["audit"]["applied"], 2)
        self.assertEqual(result["audit"]["changed_trainable_tensors"], 0)


if __name__ == "__main__":
    unittest.main()
