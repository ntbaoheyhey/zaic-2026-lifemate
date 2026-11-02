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
        value["runs"][1]["p95_seconds"] = 31.01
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

    def test_v3_promotes_native_like_evidence_legacy_rejects(self):
        value = report()
        value["runs"][0].update(timeouts=12, p95_seconds=30.0255)
        value["runs"][1].update(timeouts=9, p95_seconds=30.0214)
        for gate in ("iteration", "G1-pre"):
            self.assertTrue(module.assess(value, gate, noop_score=5)["passed"])
            self.assertFalse(module.legacy_assess(value, gate, noop_score=5)["passed"])

    def test_relative_guard_boundaries_and_unknown_timing(self):
        old, new = report()["runs"]
        new.update(timeouts=old["timeouts"], p95_seconds=old["p95_seconds"] + 1)
        self.assertTrue(module.latency_ok(old, new))
        new["timeouts"] += 1
        self.assertFalse(module.latency_ok(old, new))
        new["timeouts"] -= 1
        for p95 in (None, float("nan"), float("inf"), -1, 31.0001):
            new["p95_seconds"] = p95
            self.assertFalse(module.latency_ok(old, new))

    def test_latency_track_needs_noninferiority_and_measured_improvement(self):
        value = report()
        value["paired"].update(delta_points=0, ci95=[-0.9, 0.9])
        self.assertTrue(module.assess(value, "latency")["passed"])
        self.assertFalse(module.assess(value, "iteration")["passed"])
        value["paired"]["ci95"][0] = -1
        self.assertFalse(module.assess(value, "latency")["passed"])
        value["paired"]["ci95"][0] = -0.9
        value["runs"][1]["p95_seconds"] = 29
        self.assertFalse(module.assess(value, "latency")["passed"])
        value["runs"][0]["timeouts"] = 4
        self.assertTrue(module.assess(value, "latency")["passed"])
        value["runs"][1]["groups"]["empty"]["full_score_samples"] = 7
        self.assertFalse(module.assess(value, "latency")["passed"])

    def test_g1_and_g2_use_relative_latency(self):
        value = report(mode="live-audio")
        value["runs"][0].update(timeouts=12, p95_seconds=30.02)
        value["runs"][1].update(timeouts=9, p95_seconds=30.03)
        self.assertTrue(module.assess(value, "G2", gold_score=30)["passed"])
        confirmation = report("dev-B")
        confirmation["runs"][1]["p95_seconds"] = 31.1
        self.assertFalse(
            module.assess(report(), "G1", noop_score=5, confirmation=confirmation)[
                "passed"
            ]
        )

    def test_absolute_cuda_gate_cannot_be_satisfied_by_m3(self):
        run = report()["runs"][1]
        self.assertFalse(module.cuda_latency_ok(run))
        run.update(
            backend="transformers", device="cuda", gpu_name="T4", watchdog_seconds=30
        )
        self.assertTrue(module.cuda_latency_ok(run))
        run["p95_seconds"] = 25.01
        self.assertFalse(module.cuda_latency_ok(run))
