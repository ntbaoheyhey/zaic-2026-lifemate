import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v208_score_lr import pilot_verdict


class PilotGateTests(unittest.TestCase):
    def setUp(self):
        self.ids = [f"source-{i}" for i in range(1600)]
        self.steps = [
            {"source": sid, "loss": 2.0, "epoch": 1, "attempt": i}
            for i, sid in enumerate(self.ids, 1)
        ]
        self.baseline = [dict(row, loss=4.0) for row in self.steps]
        self.panel = {
            "complete": True,
            "score": 50,
            "execution_errors": 0,
            "timeouts": 2,
        }

    def verdict(self, **changes):
        values = {
            "ids": self.ids,
            "steps": self.steps,
            "baseline": self.baseline,
            "panel": self.panel,
            "hours": 3.9,
            "wall_seconds": 14000,
        }
        return pilot_verdict(**(values | changes))

    def test_exact_pilot_boundary_never_implies_g1_or_promotion(self):
        report = self.verdict()
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["full_fit_pilot_pass"])
        for flag in ("g1_pass", "g3_recipe_eligible", "promotion"):
            self.assertFalse(report[flag])

    def test_incomplete_or_repeated_exposure_cannot_pass(self):
        self.assertEqual(self.verdict(steps=self.steps[:-1])["status"], "INCOMPLETE")
        self.assertEqual(
            self.verdict(panel={"complete": False})["status"], "INCOMPLETE"
        )
        with self.assertRaises(ValueError):
            self.verdict(steps=self.steps + [self.steps[0]])
        with self.assertRaises(ValueError):
            self.verdict(steps=self.steps[::-1])
        with self.assertRaises(ValueError):
            self.verdict(baseline=self.baseline[::-1])

    def test_nonfinite_loss_error_or_cap_breach_blocks_scaling(self):
        steps = copy.deepcopy(self.steps)
        steps[1499]["loss"] = float("nan")
        cases = [
            {"steps": steps},
            {"hours": 4.0001},
            {"wall_seconds": 14401},
            {"panel": dict(self.panel, score=49.99)},
            {"panel": dict(self.panel, execution_errors=1)},
        ]
        for changes in cases:
            with self.subTest(changes=list(changes)):
                self.assertEqual(self.verdict(**changes)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
