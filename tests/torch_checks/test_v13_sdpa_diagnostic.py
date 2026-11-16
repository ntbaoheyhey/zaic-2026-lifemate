"""Artificial CPU operations test the protocol; no GPU/SDPA/model inference."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import v13_sdpa_diagnostic as diagnostic


class ComponentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "component"
        self.config = dict(
            diagnostic.CONFIG,
            device="cpu",
            query_heads=4,
            kv_heads=1,
            sequence=5,
            head=2,
        )
        self.calls = []
        self.backward_flags = []

    def operation(self, q, k, v, name):
        self.calls.append((name, diagnostic.effective_flags()))

        def hook(gradient):
            self.backward_flags.append((name, diagnostic.effective_flags()))
            return gradient

        q.register_hook(hook)
        return q + k.repeat_interleave(4, dim=1) + v.repeat_interleave(4, dim=1)

    def run_component(self, operation=None, **kwargs):
        return diagnostic.run_component(
            self.config,
            self.output,
            operation=operation or self.operation,
            profile=False,
            **kwargs,
        )

    def saved(self):
        return json.loads((self.output / "report.json").read_text())

    def test_fixed_six_routes_same_leaf_bytes_and_flags_through_backward(self):
        before = diagnostic.effective_flags()
        report = self.run_component()
        self.assertTrue(report["complete"])
        self.assertEqual(report["classification"], "non_reproduction_on_fixture")
        self.assertEqual([n for n, _ in self.calls], [n for n, _ in diagnostic.ROUTES])
        self.assertEqual(len(self.backward_flags), 6)
        for (_, mode), (_, flags) in zip(
            diagnostic.ROUTES, self.backward_flags, strict=True
        ):
            self.assertIs(flags["deterministic"], mode)
            self.assertIs(flags["warn_only"], False)
        for route in report["routes"]:
            for name, value in route["inputs"].items():
                self.assertEqual(value["sha256"], report["fixture"][name]["sha256"])
                self.assertTrue(value["grad_absent"])
            self.assertEqual(
                route["upstream"]["sha256"], report["fixture"]["upstream"]["sha256"]
            )
        self.assertTrue(all(p["exact"] for p in report["comparisons"].values()))
        self.assertEqual(diagnostic.effective_flags(), before)
        self.assertTrue(report["flags_restored"])

    def test_default_variation_keeps_all_predetermined_routes(self):
        def operation(q, k, v, name):
            value = self.operation(q, k, v, name)
            return value * (1.125 if name == "D2" else 1)

        report = self.run_component(operation)
        self.assertEqual(
            report["classification"], "isolated_default_variation_strict_exact"
        )
        self.assertEqual(len(report["routes"]), 6)
        self.assertGreater(report["comparisons"]["D1-D2"]["changed_element_count"], 0)
        self.assertTrue(report["comparisons"]["S1-S2"]["exact"])

    def test_strict_variation_remains_unresolved(self):
        def operation(q, k, v, name):
            return self.operation(q, k, v, name) * (1.125 if name == "S2" else 1)

        report = self.run_component(operation)
        self.assertEqual(report["classification"], "strict_variation_unresolved")
        self.assertFalse(report["readiness_pass_granted"])

    def test_nonfinite_output_is_durable_and_stops(self):
        def operation(q, k, v, name):
            return self.operation(q, k, v, name) * float("nan")

        with self.assertRaisesRegex(ValueError, "Nonfinite output"):
            self.run_component(operation)
        report = self.saved()
        self.assertFalse(report["routes"][0]["output"]["finite"])
        self.assertEqual(len(report["routes"]), 1)
        self.assertEqual(report["classification"], "incomplete_or_failed")
        self.assertTrue(report["flags_restored"])

    def test_missing_zero_nonfinite_gradient_stops_and_restores(self):
        for mode in ("missing", "zero", "nonfinite"):
            self.output = self.output.parent / mode

            def operation(q, k, v, name, mode=mode):
                if mode == "missing":
                    return q + k.repeat_interleave(4, dim=1)
                v.register_hook(lambda g: g * (0 if mode == "zero" else float("nan")))
                return self.operation(q, k, v, name)

            with self.assertRaisesRegex(ValueError, "leaf gradient"):
                self.run_component(operation)
            self.assertTrue(self.saved()["flags_restored"])
            self.assertEqual(len(self.saved()["routes"]), 1)

    def test_backward_error_restores_original_warn_only_mode(self):
        original = (
            torch.are_deterministic_algorithms_enabled(),
            torch.is_deterministic_algorithms_warn_only_enabled(),
        )
        try:
            torch.use_deterministic_algorithms(True, warn_only=True)

            def operation(q, k, v, name):
                if name == "S1":

                    def refuse(g):
                        self.assertTrue(torch.are_deterministic_algorithms_enabled())
                        self.assertFalse(
                            torch.is_deterministic_algorithms_warn_only_enabled()
                        )
                        raise RuntimeError("unsupported strict backward")

                    q.register_hook(refuse)
                return self.operation(q, k, v, name)

            with self.assertRaisesRegex(RuntimeError, "unsupported strict"):
                self.run_component(operation)
            self.assertTrue(torch.are_deterministic_algorithms_enabled())
            self.assertTrue(torch.is_deterministic_algorithms_warn_only_enabled())
            self.assertTrue(self.saved()["flags_restored"])
            self.assertEqual(len(self.saved()["routes"]), 2)
        finally:
            torch.use_deterministic_algorithms(original[0], warn_only=original[1])

    def test_immutable_source_drift_and_provenance_failure_refuse(self):
        base = diagnostic.fixture(self.config)

        def operation(q, k, v, name):
            base["q"].add_(1)
            return self.operation(q, k, v, name)

        with (
            patch.object(diagnostic, "fixture", return_value=base),
            self.assertRaisesRegex(ValueError, "Input changed"),
        ):
            self.run_component(operation)
        self.assertEqual(len(self.saved()["routes"]), 1)
        self.output = self.output.parent / "origin-refusal"

        def refuse():
            raise ValueError("active origin mismatch")

        with self.assertRaisesRegex(ValueError, "active origin"):
            self.run_component(provenance_check=refuse)
        self.assertNotIn("inputs", self.saved()["routes"][0])

    def test_wrong_output_shape_and_dtype_refuse(self):
        for mode in ("shape", "dtype"):
            self.output = self.output.parent / mode

            def operation(q, k, v, name, mode=mode):
                value = self.operation(q, k, v, name)
                return value[:, :, :1] if mode == "shape" else value.float()

            with self.assertRaisesRegex(ValueError, "Output shape/device/dtype"):
                self.run_component(operation)

    def test_fixture_generation_order_and_cast_once(self):
        actual = diagnostic.fixture(self.config)
        rng = torch.Generator(device="cpu").manual_seed(2026)
        for name, heads in (("q", 4), ("k", 1), ("v", 1), ("upstream", 4)):
            expected = (
                torch.randn((1, heads, 5, 2), generator=rng, dtype=torch.float32)
                * 0.125
            ).half()
            self.assertTrue(torch.equal(actual[name], expected))

    def test_comparison_reports_zero_reference_convention(self):
        result = diagnostic.compare({"q": torch.zeros(2)}, {"q": torch.ones(2)})
        self.assertIsNone(result["tensor_differences"][0]["normalized_l2"])
        self.assertTrue(result["tensor_differences"][0]["zero_reference_nonzero_delta"])
        self.assertEqual(result["changed_element_count"], 2)
        self.assertEqual(diagnostic.classify({}, False), "incomplete_or_failed")


if __name__ == "__main__":
    unittest.main()
