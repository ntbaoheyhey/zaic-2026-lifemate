import copy
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "check_gates", Path(__file__).resolve().parents[1] / "scripts/check_gates.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def report(partition="dev-A", mode="gold-transcript-train-diagnostic"):
    n = 152 if partition == "dev-A" else 80
    old = {
        "mode": mode,
        "samples": n,
        "score": 10,
        "timeouts": 3,
        "p95_seconds": 30,
        "groups": {
            "empty": {"score": 100, "samples": 10, "full_score_samples": 10},
            "has_write": {"score": 5, "samples": n - 20, "full_score_samples": 5},
        },
    }
    new = copy.deepcopy(old)
    new.update(score=22, timeouts=1, p95_seconds=20)
    new["groups"]["has_write"]["score"] = 18
    return {
        "partition": partition,
        "runs": [old, new],
        "paired": {"samples": n, "delta_points": 12, "ci95": [4, 20]},
    }


class GateTests(unittest.TestCase):
    def test_smoke_subset_cannot_pass_a_gate(self):
        value = report()
        value["runs"][0]["samples"] = value["runs"][1]["samples"] = value["paired"][
            "samples"
        ] = 10
        with self.assertRaises(ValueError):
            module.assess(value, "iteration")

    def test_significant_gain_does_not_bypass_latency_or_empty_guards(self):
        value = report()
        self.assertTrue(module.assess(value, "iteration")["passed"])
        value["runs"][1]["p95_seconds"] = 26
        self.assertFalse(module.assess(value, "iteration")["passed"])
        value["runs"][1]["p95_seconds"] = 20
        value["runs"][1]["groups"]["empty"]["full_score_samples"] = 7
        self.assertFalse(module.assess(value, "iteration")["passed"])

    def test_g1_precheck_is_not_full_gate_without_dev_b(self):
        value = report()
        self.assertTrue(module.assess(value, "G1-pre", noop_score=5)["passed"])
        self.assertFalse(module.assess(value, "G1", noop_score=5)["passed"])
        self.assertTrue(
            module.assess(value, "G1", noop_score=5, confirmation=report("dev-B"))[
                "passed"
            ]
        )

    def test_audio_retention_and_input_mode_are_required(self):
        value = report(mode="live-audio")
        self.assertTrue(module.assess(value, "G2", gold_score=30)["passed"])
        self.assertFalse(module.assess(value, "G2", gold_score=40)["passed"])
        with self.assertRaises(ValueError):
            module.assess(report(), "G2", gold_score=30)
