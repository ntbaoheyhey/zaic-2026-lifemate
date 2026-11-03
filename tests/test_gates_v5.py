import unittest

from test_gates import module, report


class V5GateTests(unittest.TestCase):
    def test_audio_only_and_full_partition(self):
        with self.assertRaises(ValueError):
            module.v5_assess(report(), "iteration")
        value = report(mode="live-audio")
        value["runs"][0]["samples"] = value["runs"][1]["samples"] = 10
        value["paired"]["samples"] = 10
        with self.assertRaises(ValueError):
            module.v5_assess(value, "iteration")

    def test_current_best_timeout_guard_and_gain_boundaries(self):
        value = report(mode="live-audio")
        value["runs"][0]["timeouts"] = 8
        value["runs"][1].update(timeouts=11, p95_seconds=90)
        for delta, lower, passed in [
            (0.1, 0.01, True),
            (0.1, 0, False),
            (2, -4, True),
            (0, 0, False),
        ]:
            value["paired"].update(delta_points=delta, ci95=[lower, 5])
            self.assertEqual(module.v5_assess(value, "iteration")["passed"], passed)
        value["runs"][1]["timeouts"] = 12
        self.assertFalse(module.v5_assess(value, "iteration")["passed"])
        value["runs"][1]["timeouts"] = 11
        value["runs"][1]["groups"]["empty"]["full_score_samples"] = 7
        self.assertFalse(module.v5_assess(value, "iteration")["passed"])

    def test_controller_relaxation_requires_strict_gold_evidence(self):
        audio, gold = report(mode="live-audio"), report()
        audio["paired"].update(delta_points=-1, ci95=[-5, 2])
        self.assertTrue(
            module.v5_assess(audio, "controller", gold_report=gold)["passed"]
        )
        audio["paired"]["delta_points"] = -1.001
        self.assertFalse(
            module.v5_assess(audio, "controller", gold_report=gold)["passed"]
        )
        audio["paired"]["delta_points"] = -1
        gold["paired"]["ci95"][0] = 0
        self.assertFalse(
            module.v5_assess(audio, "controller", gold_report=gold)["passed"]
        )
        gold["paired"].update(delta_points=0, ci95=[0, 0])
        audio["paired"].update(delta_points=5, ci95=[1, 9])
        self.assertFalse(
            module.v5_assess(audio, "controller", gold_report=gold)["passed"]
        )
        with self.assertRaises(ValueError):
            module.v5_assess(audio, "controller")

    def test_latency_requires_saving_noninferiority_and_guards(self):
        value = report(mode="live-audio")
        value["paired"].update(delta_points=0, ci95=[-0.99, 1])
        value["runs"][1].update(timeouts=3, p95_seconds=28)
        self.assertTrue(module.v5_assess(value, "latency")["passed"])
        value["runs"][1]["p95_seconds"] = 28.001
        self.assertFalse(module.v5_assess(value, "latency")["passed"])
        value["runs"][1].update(timeouts=0, p95_seconds=None)
        self.assertTrue(module.v5_assess(value, "latency")["passed"])
        value["paired"]["ci95"][0] = -1
        self.assertFalse(module.v5_assess(value, "latency")["passed"])
