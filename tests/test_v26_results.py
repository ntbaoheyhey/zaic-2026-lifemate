import copy
import unittest

from v26_results import delivery_gates


class DeliveryGateTests(unittest.TestCase):
    def fixture(self):
        baseline = {"samples_over_27_5s_on_t4": 38}
        counters = {"samples_over_27_5s_on_t4": 48, "timeouts_at_50s": 0}
        spec = {"adapter_sha256": {"model": "fixed"}, "controller": {"timeout": 30}}
        control = {"at_50": {"value": 80.0}, "spec": spec}
        candidate = {
            "at_50": {"value": 79.0},
            "spec": {
                **spec,
                "controller": {**spec["controller"], "recover_empty_search": True},
            },
        }
        review = {"status": "GO", "commit": "fixture"}
        return counters, baseline, candidate, control, review, "fixture"

    def test_exact_user_thresholds_pass_without_mutating_pair(self):
        args = self.fixture()
        before = copy.deepcopy(args)
        result = delivery_gates(*args)
        self.assertTrue(result["pass"])
        self.assertEqual(result["A152_delta"], -1.0)
        self.assertEqual(result["T4_over27_5_delta"], 10)
        self.assertEqual(args, before)

    def test_timeouts_slowdown_drop_and_review_each_block_delivery(self):
        for kind in ("timeout", "slow", "collapse", "NO-GO", "stale"):
            args = self.fixture()
            if kind == "timeout":
                args[0]["timeouts_at_50s"] = 1
            elif kind == "slow":
                args[0]["samples_over_27_5s_on_t4"] = 49
            elif kind == "collapse":
                args[2]["at_50"]["value"] = 78.99
            elif kind == "NO-GO":
                args[4]["status"] = kind
            else:
                args[4]["commit"] = "old"
            result = delivery_gates(*args)
            self.assertFalse(result["pass"], kind)
            if kind == "slow":
                self.assertEqual(result["required_recovery_cap_if_slow_gate_fails"], 1)

    def test_mismatched_weights_cannot_be_a_controller_comparison(self):
        args = self.fixture()
        args[2]["spec"]["adapter_sha256"] = {"model": "other"}
        with self.assertRaises(ValueError):
            delivery_gates(*args)


if __name__ == "__main__":
    unittest.main()
