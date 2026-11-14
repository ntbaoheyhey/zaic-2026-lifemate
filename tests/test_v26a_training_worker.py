import base64
import copy
import hashlib
import math
import unittest

from v22_training import nonfinite_gradient_stop
from v26a_training_worker import segment_eligible, validate


class G1TrainingContractTest(unittest.TestCase):
    def plan(self):
        content = b"synthetic pool fixture"
        pin = hashlib.sha256(content).hexdigest()
        return {
            "authorization": "USER-APPROVED v26-A A3",
            "training": True,
            "promotion": False,
            "mode": "pilot",
            "hard_wall_seconds": 9000,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "files": {"pools/G1_MIX.jsonl": base64.b64encode(content).decode()},
            "pins": {"pools/G1_MIX.jsonl": pin},
            "g1_review": {"verdict": "GO", "arm": "G1a", "training_sha256": pin},
            "config": {
                "arm_name": "G1a",
                "pools": {"G1_MIX": "pools/G1_MIX.jsonl"},
                "pool_pins": {"G1_MIX": pin},
                "initial_loss_scale": 256.0,
                "checkpoint_interval": 360,
                "planned_updates": 650,
                "arm": {"epochs": 1, "learning_rate": 1.25e-5, "time_cap_hours": 14},
                "strict_nonfinite_gradients": True,
                "evaluation_spec": {"alpha": 1, "controller": {"date_table": True}},
            },
        }

    def test_c_go_and_exact_pool_are_required_before_training(self):
        plan = self.plan()
        validate(plan)
        for key, value in [
            ("verdict", "PENDING"),
            ("arm", "G1b"),
            ("training_sha256", "changed"),
        ]:
            bad = copy.deepcopy(plan)
            bad["g1_review"][key] = value
            with self.assertRaises(ValueError):
                validate(bad)

    def test_continuation_requires_pass_and_cumulative_budget(self):
        plan = self.plan()
        plan.update(mode="continuation", resume={"receipt_sha256": "fixed"})
        with self.assertRaises(ValueError):
            validate(plan)
        plan["pilot_gate"] = {
            "verdict": "PASS",
            "training_sha256": plan["config"]["pool_pins"]["G1_MIX"],
        }
        validate(plan)
        plan["config"]["charged_seconds"] = 14 * 3600 - plan["hard_wall_seconds"] + 1
        with self.assertRaises(ValueError):
            validate(plan)

    def test_nonfinite_arithmetic_stops_g1_without_changing_older_arms(self):
        for value in (math.inf, -math.inf, math.nan):
            self.assertTrue(
                nonfinite_gradient_stop({"strict_nonfinite_gradients": True}, value)
            )
            self.assertFalse(nonfinite_gradient_stop({}, value))
        self.assertFalse(
            nonfinite_gradient_stop({"strict_nonfinite_gradients": True}, 4.0)
        )
        result = {"stop": "segment-source-limit", "state": {"sources_seen": 360}}
        self.assertTrue(segment_eligible(result, "pilot"))
        result["state"]["nonfinite_gradient"] = True
        self.assertFalse(segment_eligible(result, "pilot"))

    def test_incomplete_final_epoch_is_never_a_completed_arm(self):
        result = {
            "stop": "segment-time-cap",
            "state": {"sources_seen": 2000, "epoch": 0},
        }
        self.assertFalse(segment_eligible(result, "continuation"))
        result.update(stop="epochs-complete", state={"sources_seen": 2600, "epoch": 1})
        self.assertTrue(segment_eligible(result, "continuation"))

    def test_mid_checkpoint_needs_a_passing_pilot_and_exact_source_boundary(self):
        plan = self.plan()
        plan.update(
            mode="mid",
            stop_at_sources=1440,
            resume={"next_position": {"sources_seen": 360}},
        )
        with self.assertRaises(ValueError):
            validate(plan)
        plan["pilot_gate"] = {
            "verdict": "PASS",
            "training_sha256": plan["config"]["pool_pins"]["G1_MIX"],
        }
        validate(plan)
        plan["stop_at_sources"] = 1500
        with self.assertRaises(ValueError):
            validate(plan)
        self.assertTrue(
            segment_eligible(
                {"stop": "segment-source-limit", "state": {"sources_seen": 1440}}, "mid"
            )
        )
        self.assertFalse(
            segment_eligible(
                {"stop": "segment-time-cap", "state": {"sources_seen": 1200}}, "mid"
            )
        )


if __name__ == "__main__":
    unittest.main()
