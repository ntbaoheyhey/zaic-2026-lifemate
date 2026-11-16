import argparse
import sys
import unittest
from unittest.mock import patch

from test_gates import module, report

from lifemate import cli


class V4GateTests(unittest.TestCase):
    def test_timeout_tolerance_and_empty_guard_boundaries(self):
        value = report()
        value["runs"][1].update(timeouts=6, p95_seconds=40)
        self.assertTrue(module.v4_assess(value, "iteration")["passed"])
        self.assertFalse(module.v3_assess(value, "iteration")["passed"])
        value["runs"][1]["timeouts"] = 7
        self.assertFalse(module.v4_assess(value, "iteration")["passed"])
        value["runs"][1]["timeouts"] = 6
        value["runs"][1]["groups"]["empty"]["full_score_samples"] = 8
        self.assertTrue(module.v4_assess(value, "iteration")["passed"])
        value["runs"][1]["groups"]["empty"]["full_score_samples"] = 7
        self.assertFalse(module.v4_assess(value, "iteration")["passed"])

    def test_gain_requires_strict_ci_or_two_point_threshold(self):
        value = report()
        for delta, lower, expected in [
            (0.82, 0, False),
            (0.82, 0.01, True),
            (2, -1, True),
            (0, 0, False),
        ]:
            with self.subTest(delta=delta, lower=lower):
                value["paired"].update(delta_points=delta, ci95=[lower, 3])
                self.assertEqual(
                    module.v4_assess(value, "iteration")["passed"], expected
                )

    def test_audio_ratio_warns_but_does_not_override_score_decision(self):
        value = report(mode="live-audio")
        result = module.v4_assess(value, "G2", gold_score=50)
        self.assertTrue(result["passed"])
        self.assertTrue(result["asr_bottleneck_warning"])
        self.assertAlmostEqual(result["audio_gold_ratio"], 0.44)
        value["paired"].update(delta_points=0.5, ci95=[0, 1])
        self.assertFalse(module.v4_assess(value, "G2", gold_score=50)["passed"])
        with self.assertRaises(ValueError):
            module.v4_assess(report(), "G2", gold_score=50)

    def test_latency_only_needs_noninferiority_and_actual_saving(self):
        value = report()
        value["paired"].update(delta_points=0, ci95=[-0.99, 1])
        value["runs"][1].update(timeouts=3, p95_seconds=28)
        self.assertTrue(module.v4_assess(value, "latency")["passed"])
        value["runs"][1]["p95_seconds"] = 28.001
        self.assertFalse(module.v4_assess(value, "latency")["passed"])
        value["runs"][1].update(timeouts=0, p95_seconds=100)
        self.assertTrue(module.v4_assess(value, "latency")["passed"])
        value["paired"]["ci95"][0] = -1
        self.assertFalse(module.v4_assess(value, "latency")["passed"])
        value["paired"].update(delta_points=12, ci95=[4, 20])
        value["runs"][1].update(timeouts=3, p95_seconds=30)
        self.assertFalse(module.v4_assess(value, "latency")["passed"])

    def test_g1_confirmation_retains_score_checks_without_m3_p95_veto(self):
        confirmation = report("dev-B")
        confirmation["runs"][0].update(timeouts=2, p95_seconds=27.8943)
        confirmation["runs"][1].update(timeouts=4, p95_seconds=29.397)
        self.assertTrue(
            module.v4_assess(report(), "G1", noop_score=5, confirmation=confirmation)[
                "passed"
            ]
        )
        self.assertFalse(
            module.v3_assess(report(), "G1", noop_score=5, confirmation=confirmation)[
                "passed"
            ]
        )
        confirmation["paired"]["delta_points"] = 4.99
        self.assertFalse(
            module.v4_assess(report(), "G1", noop_score=5, confirmation=confirmation)[
                "passed"
            ]
        )
        self.assertFalse(module.v4_assess(report(), "G1", noop_score=5)["passed"])

    def test_smoke_and_invalid_timeout_counts_cannot_pass(self):
        value = report()
        for timeouts in (-1, 153):
            value["runs"][1]["timeouts"] = timeouts
            self.assertFalse(module.v4_assess(value, "iteration")["passed"])
        value = report()
        value["runs"][0]["samples"] = value["runs"][1]["samples"] = value["paired"][
            "samples"
        ] = 10
        with self.assertRaises(ValueError):
            module.v4_assess(value, "iteration")


class V4CliTests(unittest.TestCase):
    def parse_infer(self, extra):
        original = argparse.ArgumentParser.parse_args
        captured = []

        class Parsed(Exception):
            pass

        def capture(parser, *args, **kwargs):
            captured.append(original(parser, *args, **kwargs))
            raise Parsed

        argv = [
            "lifemate",
            "infer",
            "--root",
            "unused",
            "--model",
            "models/test",
            "--output",
            "unused.jsonl",
            *extra,
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(argparse.ArgumentParser, "parse_args", capture),
            self.assertRaises(Parsed),
        ):
            cli.main()
        return captured[0]

    def test_native_default_and_optional_flags_off(self):
        args = self.parse_infer([])
        self.assertEqual(args.controller, "native")
        for flag in (
            "ask_continues",
            "recheck_empty_done",
            "compact_tool_spec",
            "normalize_arguments",
            "ask_policy_fix",
        ):
            self.assertFalse(getattr(args, flag))

    def test_explicit_baseline_remains_available(self):
        self.assertEqual(
            self.parse_infer(["--controller", "baseline"]).controller, "baseline"
        )
