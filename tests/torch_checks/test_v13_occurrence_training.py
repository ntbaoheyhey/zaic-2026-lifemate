"""Injected tiny CPU loader through the unchanged real strict observer/core."""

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
import hashlib

from multi_epoch_plan import build_plan
from strict_training_observer import train_strict
from v13_cuda_readiness import value_sha
from v13_occurrence_training import prepare_occurrences
from v13_train_paired import execute_training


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

    def save_pretrained(self, path, safe_serialization):
        assert safe_serialization is True
        path.mkdir()
        (path / "adapter_model.safetensors").write_bytes(b"artificial-export-only")


class OccurrenceIntegrationTests(unittest.TestCase):
    def setUp(self):
        threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, threads)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_arm(self, name, size=3069):
        def loader(*args):
            torch.manual_seed(2026)
            random.seed(2026)
            return Tiny(), {"injected_cpu": True}

        def cpu_observer(*args, **kwargs):
            self.assertEqual(kwargs["device"], "cuda:0")
            self.assertIs(kwargs["dtype"], torch.float16)
            kwargs["device"] = "cpu"
            return train_strict(*args, **kwargs)

        plan = build_plan(
            [
                {"id": f"slot:{i}", "source_id": f"original-source:{i % 2}"}
                for i in range(size)
            ],
            epochs=1,
            accumulation=8,
            seed=2026,
            peak_lr=1e-4,
            pins={k: c * 64 for k, c in zip(("data", "code", "render"), "abc")},
        )
        # Each assistant ID enters RawCompletionDataset once. Extra planner
        # slots reference original rows; the core receives the adapter output.
        prefix = 2450 if size == 3069 else 8
        rows, proofs, slots = {}, {}, []
        for i in range(prefix):
            ident = f"original:{i}"
            sid = f"original-source:{i % 2}"
            rows[ident] = {
                "id": ident,
                "source_id": sid,
                "prompt": "01",
                "completion": "2",
                "prompt_tokens": 2,
                "completion_tokens": 1,
                "total_tokens": 3,
            }
            proofs[ident] = {
                "id": ident,
                "source_id": sid,
                "prompt_sha256": hashlib.sha256(b"01").hexdigest(),
                "completion_sha256": hashlib.sha256(b"2").hexdigest(),
                "tokens_sha256": value_sha([0, 1, 2]),
                "prompt_ids_sha256": value_sha([0, 1]),
                "completion_ids_sha256": value_sha([2]),
                "offset": 2,
                "length": 3,
                "demonstration_sources": [],
            }
        for i in range(size):
            ident = f"original:{i if i < prefix else i - prefix}"
            slots.append(
                {
                    "slot": i,
                    "id": f"slot:{i}",
                    "row_id": ident,
                    "source_id": rows[ident]["source_id"],
                    "occurrence": ("original:" if i < prefix else "repeat:") + ident,
                    "demonstration_sources": [],
                }
            )
        tokenizer = SimpleNamespace(
            encode=lambda text, add_special_tokens=False: [int(c) for c in text]
        )
        examples = prepare_occurrences(
            rows,
            slots,
            plan,
            tokenizer,
            {"original-source:0", "original-source:1"},
            proofs,
        )
        self.assertIs(examples[0], examples[prefix])
        with (
            patch("v13_cuda_readiness.load_foundation", side_effect=loader),
            patch("strict_training_observer.train_strict", side_effect=cpu_observer),
        ):
            return execute_training(
                {"loss_reduction": "sequence_mean"},
                plan,
                examples,
                "unused",
                self.root / name,
                {"scope": "artificial CPU occurrence integration"},
            )

    def test_full384_both_initial_states_identical_final5_no_intermediate_export(self):
        for name in ["a", "b"]:
            result = self.run_arm(name)
            self.assertTrue(result["valid"])
            self.assertEqual(result["audit"]["applied"], 384)
            self.assertEqual(result["audit"]["checkpoint_attempts"], [0, 384])
            self.assertEqual(len(result["audit"]["completed_groups"][-1]["losses"]), 5)
            self.assertFalse(result["audit"]["resume_allowed"])
            self.assertEqual(
                sorted(
                    p.name for p in (self.root / name / "training").glob("attempt-*")
                ),
                ["attempt-000000", "attempt-000384"],
            )
        for filename in [
            "initial-adapter.json",
            "initial-rng.json",
            "initial-frozen.json",
        ]:
            self.assertEqual(
                (self.root / "a" / filename).read_bytes(),
                (self.root / "b" / filename).read_bytes(),
            )

    def assert_failed(self, name, attempted, applied, skipped):
        root = self.root / name
        terminal = json.loads((root / "terminal.json").read_text())
        audit = json.loads((root / "training/strict-audit.json").read_text())
        self.assertFalse(terminal["valid"])
        self.assertFalse((root / "final-adapter").exists())
        self.assertEqual(
            (audit["attempted"], audit["applied"], audit["skipped"]),
            (attempted, applied, skipped),
        )
        self.assertEqual(audit["core_journal_completed"], applied)
        self.assertFalse(audit["resume_allowed"])
        self.assertFalse((root / "training/attempt-000002").exists())

    def test_late_nonfinite_durable_attempt_and_no_export(self):
        import multi_epoch_cuda as core

        raw = core.completion_loss
        calls = 0

        def loss(*args):
            nonlocal calls
            calls += 1
            value, count = raw(*args)
            return (value * float("inf") if calls == 9 else value), count

        with (
            patch.object(core, "completion_loss", loss),
            self.assertRaisesRegex(ValueError, "Nonfinite completion"),
        ):
            self.run_arm("nonfinite", 9)
        self.assert_failed("nonfinite", 2, 1, 0)

    def test_late_real_amp_skip_durable_attempt_and_no_export(self):
        raw = torch.amp.GradScaler.step
        calls = 0

        def step(scaler, optimizer, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                for value in scaler._per_optimizer_states[id(optimizer)][
                    "found_inf_per_device"
                ].values():
                    value.fill_(1)
            return raw(scaler, optimizer, *args, **kwargs)

        with (
            patch.object(torch.amp.GradScaler, "step", step),
            self.assertRaisesRegex(ValueError, "AMP skipped"),
        ):
            self.run_arm("skip", 9)
        self.assert_failed("skip", 2, 1, 1)


if __name__ == "__main__":
    unittest.main()
