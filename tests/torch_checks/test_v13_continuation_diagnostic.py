"""Artificial CPU checks of observational continuation diagnosis only."""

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
import multi_epoch_cuda as core
import v13_continuation_diagnostic as diagnostic
import v13_cuda_readiness as readiness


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


class ContinuationDiagnosticTests(unittest.TestCase):
    def setUp(self):
        threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, threads)
        torch.manual_seed(2026)
        random.seed(2026)
        self.model = Tiny()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        rows = [
            {"id": "a", "tokens": [0, 2, 1, 4, 3], "offset": 3},
            {"id": "b", "tokens": [1, 5, 2, 6, 3, 4, 2], "offset": 1},
        ]
        self.examples = [(r["tokens"], r["offset"]) for r in rows]
        self.plan = readiness.plan_for(
            rows, 2, {k: c * 64 for k, c in zip(("data", "code", "render"), "abc")}
        )
        self.provenance = {"test": "artificial CPU only"}

    def run_diagnostic(self):
        return diagnostic.run_diagnostic(
            self.model,
            self.examples,
            self.plan,
            self.root / "diagnosis",
            self.provenance,
            device="cpu",
            dtype=torch.float16,
        )

    def test_three_routes_match_unobserved_arithmetic_and_rng(self):
        initial = readiness.capture_initial(self.model)
        report = self.run_diagnostic()
        self.assertTrue(report["passed_finite_protocol"])
        self.assertEqual(
            report["diagnosis"]["classification"], "no_observed_divergence"
        )
        self.assertTrue(all(c["exact"] for c in report["comparisons"].values()))
        self.assertIn("gradients-A1-C1", report["comparisons"])
        readiness.reset_initial(self.model, initial)
        core.train_epochs(
            self.model,
            self.examples,
            self.plan,
            output=self.root / "plain",
            checkpoint_attempts=[0, 1, 2],
            provenance=self.provenance,
            device="cpu",
            dtype=torch.float16,
            scaler=torch.amp.GradScaler("cpu", init_scale=128),
        )
        plain = torch.load(
            self.root / "plain/attempt-000002/state.pt", weights_only=True
        )
        for arm in ("A", "B", "C"):
            actual = torch.load(
                self.root / "diagnosis" / arm / "attempt-000002/state.pt",
                weights_only=True,
            )
            self.assertTrue(readiness.exact_equal(plain, actual))

    def test_corrupted_restore_is_distinct_from_repeated_computation(self):
        restore = core._restore

        def corrupt(*args, **kwargs):
            result = restore(*args, **kwargs)
            with torch.no_grad():
                kwargs["model"].head.weight[0, 0].add_(0.25)
            return result

        with patch.object(core, "_restore", corrupt):
            report = self.run_diagnostic()
        self.assertEqual(
            report["diagnosis"]["classification"], "immediate_restore_mismatch"
        )
        self.assertEqual(report["first_observed_state_mismatch"], "restore-C1")
        diff = report["comparisons"]["restore-C1"]
        self.assertEqual(diff["changed_element_count"], 1)
        self.assertAlmostEqual(diff["max_abs"], 0.25)
        self.assertTrue(report["comparisons"]["A1-B1"]["exact"])

    def test_pre_restore_repeat_mismatch_is_recorded_without_early_abort(self):
        reset = readiness.reset_initial
        count = 0

        def perturb(model, initial):
            nonlocal count
            reset(model, initial)
            count += 1
            if count == 2:
                with torch.no_grad():
                    model.head.weight[0, 0].add_(0.125)

        with patch.object(readiness, "reset_initial", perturb):
            report = self.run_diagnostic()
        self.assertEqual(
            report["diagnosis"]["classification"],
            "repeated_computation_or_untracked_state",
        )
        self.assertEqual(report["first_observed_state_mismatch"], "A0-B0")
        self.assertEqual(len(report["completed_routes"]), 4)
        self.assertTrue(report["comparisons"]["restore-C1"]["exact"])

    def test_nonfinite_gradient_persists_first_failure(self):
        self.model.head.weight.register_hook(lambda grad: grad * float("inf"))
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            self.run_diagnostic()
        report = json.loads((self.root / "diagnosis/report.json").read_text())
        self.assertFalse(report["passed_finite_protocol"])
        self.assertEqual(
            report["diagnosis"]["classification"], "incomplete_finite_failure"
        )
        self.assertFalse((self.root / "diagnosis/B").exists())
        self.assertTrue((self.root / "diagnosis/A/observations-initial.json").exists())

    def test_serialized_metadata_corruption_is_recorded(self):
        publish = core._publish

        def corrupt(path, **kwargs):
            publish(path, **kwargs)
            if path.parent.name == "A" and path.name == "attempt-000000":
                metadata = path / "checkpoint.json"
                document = json.loads(metadata.read_text())
                document["identity"]["artificial_corruption"] = True
                metadata.write_text(json.dumps(document))

        with patch.object(core, "_publish", corrupt):
            report = self.run_diagnostic()
        self.assertEqual(report["diagnosis"]["classification"], "serialization_mismatch")
        self.assertEqual(report["first_observed_state_mismatch"], "serialization-A0")
        self.assertFalse(report["comparisons"]["serialization-A0"]["metadata_equal"])

    def test_capture_does_not_consume_rng_and_records_devices(self):
        optimizer = torch.optim.AdamW(self.model.head.parameters(), lr=1e-4)
        scaler = torch.amp.GradScaler("cpu", init_scale=128)
        before = readiness.capture_initial(self.model)
        snap = diagnostic.capture(self.model, optimizer, scaler, {})
        diagnostic.describe(snap)
        diagnostic.compare_snapshots(snap, snap)
        self.assertTrue(
            readiness.exact_equal(before, readiness.capture_initial(self.model))
        )
        self.assertEqual(snap["devices"]["/trainable/head.weight"], "cpu")
        self.assertEqual(snap["frozen_devices"]["embedding.weight"], "cpu")

    def test_magnitude_schema_and_zero_denominator(self):
        value = diagnostic.compare({"x": torch.zeros(2)}, {"x": torch.ones(2)})
        row = value["tensor_differences"][0]
        self.assertIsNone(row["normalized_l2"])
        self.assertTrue(row["zero_reference_nonzero_delta"])
        self.assertEqual(row["changed_elements"], 2)
        self.assertFalse(
            diagnostic.compare({"x": torch.zeros(2)}, {"x": None})["exact"]
        )
        self.assertFalse(diagnostic.compare({"x": 1}, {"y": 1})["schema_equal"])
        self.assertFalse(
            diagnostic.compare({"x": torch.zeros(2)}, {"x": torch.zeros(3)})["exact"]
        )

    def test_classification_preserves_mixed_and_unknown(self):
        result = diagnostic.classify(
            {"restore-C1": {"exact": False}, "A1-B1": {"exact": False}}
        )
        self.assertEqual(result["classification"], "mixed")
        self.assertFalse(result["readiness_pass_granted"])
        self.assertEqual(
            diagnostic.classify({"unknown": {"exact": False}})["classification"],
            "undetermined",
        )
        self.assertEqual(
            diagnostic.classify({"A2-C2": {"exact": False}})["classification"],
            "resume_path_discrepancy",
        )


if __name__ == "__main__":
    unittest.main()
