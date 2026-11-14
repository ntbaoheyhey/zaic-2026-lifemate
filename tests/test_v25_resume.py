import copy
import unittest

from v22_training import fingerprint
from v25_resume_prepare import continuation


class CardResumeTests(unittest.TestCase):
    def fixture(self, arm="KB"):
        config = {
            "arm_name": arm,
            "arm": {"source_budget": 4370, "time_cap_hours": 21 if arm == "KB" else 8},
            "pool_pins": {"GOLD_ALL": "unchanged"},
            "planned_updates": 2185,
            "lr_schedule_offset": 0,
        }
        state = {
            "fingerprint": fingerprint(config["arm"], config["pool_pins"]),
            "epoch": 0,
            "cursor": 2880,
            "sources_seen": 2880,
            "attempted_updates": 1440,
            "updates": 1437,
            "skips": 3,
            "nonfinite_loss": False,
        }
        receipt = {
            "fingerprint": state["fingerprint"],
            "next_position": {k: state[k] for k in ("epoch", "cursor", "sources_seen")},
            "files_sha256": {
                "optimizer.pt": "optimizer",
                "adapter/adapter_model.safetensors": "adapter",
            },
        }
        score = {
            "job": "v25d-fixture",
            "sources_seen": 2880,
            "verdict": {"status": "NO_COLLAPSE_ALARM"}
            if arm == "KB"
            else {"status": "COMPLETE", "value": "pass"},
        }
        plan = {
            "job": "v25d-fixture",
            "config": config,
            "hard_wall_seconds": 41400 if arm == "KB" else 14400,
        }
        return plan, state, receipt, score

    def test_resume_keeps_the_original_cosine_and_exact_state(self):
        plan, state, receipt, score = self.fixture()
        before = copy.deepcopy((plan, state, receipt, score))
        child = continuation(plan, state, receipt, score, 21000.2)
        self.assertEqual(child["segment_sources"], 1490)
        self.assertEqual(child["hard_wall_seconds"], 41400)
        self.assertEqual(child["config"]["charged_seconds"], 21001)
        self.assertEqual(child["resume"]["next_position"], receipt["next_position"])
        for key in ("arm", "pool_pins", "planned_updates", "lr_schedule_offset"):
            self.assertEqual(child["config"][key], plan["config"][key])
        self.assertEqual((plan, state, receipt, score), before)

    def test_k1_and_kb_use_their_different_user_authorized_gates(self):
        for arm in ("K1", "KB"):
            plan, state, receipt, score = self.fixture(arm)
            child = continuation(plan, state, receipt, score, 14000)
            self.assertLessEqual(
                child["hard_wall_seconds"] + 14000, (8 if arm == "K1" else 21) * 3600
            )
            for verdict in (
                {"status": "STOP"},
                {"status": "BASELINE_PENDING"},
                {"status": "COMPLETE", "value": "fail"},
            ):
                with self.assertRaises(ValueError):
                    continuation(
                        plan, state, receipt, {**score, "verdict": verdict}, 14000
                    )

    def test_missing_optimizer_nonfinite_state_and_invalid_time_cannot_resume(self):
        plan, state, receipt, score = self.fixture()
        for elapsed in (0, -1, float("nan"), 41401):
            with self.assertRaises(ValueError):
                continuation(plan, state, receipt, score, elapsed)
        for changes in (
            {"nonfinite_loss": True},
            {"fingerprint": "different"},
            {"cursor": 3000},
        ):
            with self.assertRaises(ValueError):
                continuation(plan, {**state, **changes}, receipt, score, 10000)
        with self.assertRaises(ValueError):
            continuation(plan, state, {**receipt, "files_sha256": {}}, score, 10000)
        with self.assertRaises(ValueError):
            continuation(plan, state, {**receipt, "next_position": {}}, score, 10000)


if __name__ == "__main__":
    unittest.main()
