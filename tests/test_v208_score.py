import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v208_score import continuation_decision, verified_plan


class V208ScoringTests(unittest.TestCase):
    def setUp(self):
        self.rule = {
            "h150_minimum": 45,
            "a152_execution_errors_maximum": 0,
            "scoring": "local-only",
            "stop_after_epoch": 1,
        }
        self.config = {
            "fit_arm": "G1-B",
            "epoch_one_gate": self.rule,
            "hard_wall_seconds": 43200,
        }
        self.boundary = {
            "epoch": 1,
            "rule": self.rule,
            "training_continued": False,
            "epoch_complete": True,
            "state": "AWAIT_LOCAL_EPOCH_ONE_GATE",
            "original_attempt_cap_seconds": 43200,
        }
        self.spec = {
            "checkpoint_complete": True,
            "adapter_directory": "fit/epoch-001",
            "alpha": 1.0,
        }
        self.wall = {"hard_budget_seconds": 43200, "elapsed_seconds": 25000.5}
        self.report = {
            "status": "RETURN_G0_BUG",
            "g3_recipe_eligible": False,
            "public_candidate": False,
            "panels": {
                "H150": {"complete": True, "score": 45, "execution_errors": 0},
                "A152": {"complete": True, "score": 35, "execution_errors": 0},
            },
        }

    def decide(self, **changes):
        args = {
            "report": self.report,
            "boundary": self.boundary,
            "spec": self.spec,
            "wall": self.wall,
            "config": self.config,
        }
        return continuation_decision(**(args | changes))

    def test_early_continue_does_not_promote_or_reset_attempt_budget(self):
        result = self.decide(actual_hours=7.1)
        self.assertEqual(result["early_gate"], "CONTINUE")
        self.assertTrue(result["continuation_eligible"])
        self.assertEqual(result["remaining_seconds"], 17640)
        self.assertFalse(result["g3_recipe_eligible"])
        self.assertFalse(result["public_candidate"])
        self.assertFalse(result["promotion"])
        exhausted = self.decide(actual_hours=12)
        self.assertEqual(exhausted["early_gate"], "CONTINUE")
        self.assertFalse(exhausted["continuation_eligible"])
        self.assertEqual(exhausted["remaining_seconds"], 0)

    def test_no_continuation_from_partial_epoch_partial_panel_or_wrong_alpha(self):
        for spec in (
            dict(self.spec, checkpoint_complete=False),
            dict(self.spec, alpha=0.5),
        ):
            self.assertEqual(self.decide(spec=spec)["early_gate"], "INCOMPLETE_STOP")
        self.assertEqual(
            self.decide(boundary=dict(self.boundary, epoch_complete=False))[
                "early_gate"
            ],
            "INCOMPLETE_STOP",
        )
        report = copy.deepcopy(self.report)
        report["panels"]["H150"] = {"complete": False}
        self.assertEqual(self.decide(report=report)["early_gate"], "INCOMPLETE_STOP")
        report = copy.deepcopy(self.report)
        report["panels"]["A152"]["execution_errors"] = 1
        self.assertEqual(self.decide(report=report)["early_gate"], "STOP")

    def test_budget_and_boundary_tampering_fail_before_a_launch_decision(self):
        for change in (
            {"boundary": dict(self.boundary, original_attempt_cap_seconds=50000)},
            {"boundary": dict(self.boundary, training_continued=True)},
            {"boundary": dict(self.boundary, epoch=2)},
            {"wall": dict(self.wall, elapsed_seconds=float("nan"))},
            {"actual_hours": -1},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.decide(**change)

    def test_collection_from_another_run_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = root / "plan.json"
            plan.write_text(json.dumps({"job": "expected", "pins": {}, "model": {}}))
            (root / "input-provenance.json").write_text(json.dumps({"job": "wrong"}))
            with self.assertRaisesRegex(ValueError, "approved plan"):
                verified_plan(plan, root)


if __name__ == "__main__":
    unittest.main()
