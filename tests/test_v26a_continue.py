import copy
import tempfile
import unittest
from pathlib import Path

import test_v26a_score as score_tests
import test_v26a_training_worker as worker_tests
from v22_training import fingerprint
from v26a_continue import resume_plan
from v26a_score import pilot_gate
from v26a_training_plan import sha
from v26a_training_worker import validate

from lifemate.run_io import atomic_json


class G1ContinuationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = worker_tests.G1TrainingContractTest().plan()
        self.plan.update(job="child", smoke=False)
        config = self.plan["config"]
        state = {
            "epoch": 0,
            "cursor": 360,
            "sources_seen": 360,
            "fingerprint": fingerprint(config["arm"], config["pool_pins"]),
        }
        atomic_json(self.root / "fit/latest.json", {**state, "checkpoint": "c00000360"})
        checkpoint = self.root / "fit/checkpoints/c00000360"
        atomic_json(checkpoint / "training.json", {"state": state})
        atomic_json(
            checkpoint / "resume-receipt.json",
            {
                "fingerprint": state["fingerprint"],
                "next_position": {
                    k: state[k] for k in ("epoch", "cursor", "sources_seen")
                },
                "files_sha256": {"training.json": sha(checkpoint / "training.json")},
            },
        )
        atomic_json(
            self.root / "wall-result.json", {"exit_code": 0, "elapsed_seconds": 8000}
        )
        self.finished = {"state": state, "stop": "segment-source-limit"}
        atomic_json(self.root / "fit/training-finished.json", self.finished)
        self.pilot, self.baseline = score_tests.G1PilotScoreTests().reports()
        self.pilot["training_sha256"] = config["pool_pins"]["G1_MIX"]
        self.pilot["pilot_gate"] = pilot_gate(self.pilot, self.baseline)

    def test_exact_resume_keeps_data_order_schedule_and_charges_actual_wall(self):
        original = copy.deepcopy(self.plan)
        result = resume_plan(
            self.plan, self.root, "next", self.pilot, self.baseline, "continuation", 11
        )
        self.assertEqual(self.plan, original)
        self.assertEqual(result["config"]["charged_seconds"], 8000)
        self.assertEqual(result["hard_wall_seconds"], 39600)
        self.assertEqual(result["config"]["planned_updates"], 650)
        self.assertEqual(
            result["resume"]["next_position"],
            {"epoch": 0, "cursor": 360, "sources_seen": 360},
        )
        self.assertEqual(result["pins"], original["pins"])
        validate(result)

    def test_failed_pilot_nonfinite_segment_or_exhausted_budget_cannot_continue(self):
        bad = copy.deepcopy(self.pilot)
        bad["value"] = 68
        with self.assertRaises(ValueError):
            resume_plan(
                self.plan, self.root, "next", bad, self.baseline, "continuation", 11
            )
        self.finished["state"]["nonfinite_gradient"] = True
        atomic_json(self.root / "fit/training-finished.json", self.finished)
        with self.assertRaises(ValueError):
            resume_plan(
                self.plan,
                self.root,
                "next",
                self.pilot,
                self.baseline,
                "continuation",
                11,
            )
        self.finished["state"]["nonfinite_gradient"] = False
        atomic_json(self.root / "fit/training-finished.json", self.finished)
        self.plan["config"]["charged_seconds"] = 44000
        with self.assertRaises(ValueError):
            resume_plan(
                self.plan,
                self.root,
                "next",
                self.pilot,
                self.baseline,
                "continuation",
                11,
            )

    def test_g1a_mid_stops_at_a_saved_boundary_without_restarting_the_epoch(self):
        result = resume_plan(
            self.plan, self.root, "mid", self.pilot, self.baseline, "mid", 5
        )
        self.assertEqual(result["stop_at_sources"], 1440)
        self.assertEqual(result["resume"]["next_position"]["sources_seen"], 360)
        validate(result)

    def test_long_segment_uses_remaining_arm_budget_including_failed_attempts(self):
        self.plan["config"]["charged_seconds"] = 658.290755880999
        atomic_json(
            self.root / "wall-result.json",
            {"exit_code": 0, "elapsed_seconds": 7000},
        )
        result = resume_plan(
            self.plan, self.root, "next", self.pilot, self.baseline, "continuation", 14
        )
        self.assertEqual(result["config"]["charged_seconds"], 7658.290755880999)
        self.assertEqual(result["hard_wall_seconds"], 42741)
        self.assertLessEqual(
            result["config"]["charged_seconds"] + result["hard_wall_seconds"],
            14 * 3600,
        )
        self.assertEqual(result["pins"], self.plan["pins"])
        validate(result)

    def test_requested_cap_below_remaining_budget_is_retained(self):
        result = resume_plan(
            self.plan,
            self.root,
            "next",
            self.pilot,
            self.baseline,
            "continuation",
            11.5,
        )
        self.assertEqual(result["hard_wall_seconds"], 41400)
        validate(result)

    def test_invalid_caps_do_not_prepare_a_continuation(self):
        for hours in (float("nan"), float("inf"), -1, 0, 14.01):
            with self.subTest(hours=hours), self.assertRaises(ValueError):
                resume_plan(
                    self.plan,
                    self.root,
                    "next",
                    self.pilot,
                    self.baseline,
                    "continuation",
                    hours,
                )


if __name__ == "__main__":
    unittest.main()
