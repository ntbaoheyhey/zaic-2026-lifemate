import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_train_core import fit_recipe


class FitRecipeTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{"id": "gold-a", "parent_id": "train-a"}, {"id": "program-b"}]
        self.config = {
            "variant": "G1",
            "epochs": 2,
            "projected_train_seconds": 39600,
            "hard_wall_seconds": 43200,
            "source_ids": [row["id"] for row in self.rows],
            "excluded_ancestry": ["heldout-a"],
            "pilot_verdict": {
                "status": "PASS",
                "teacher_forced": {
                    "complete_sources": True,
                    "exact_action_percent": 95,
                },
                "panels": {"train100": {"complete": True, "score": 85}},
            },
        }

    def test_g1_keeps_fixed_gate_boundaries_and_rejects_partial_or_forged_pass(self):
        recipe = fit_recipe(self.config, self.rows)
        self.assertEqual(recipe["epochs"], 2)
        self.assertTrue(recipe["epoch_checkpoints"])
        self.assertIsNone(recipe["stop_loss"])
        for field, value in [
            ("exact_action_percent", 94.999),
            ("exact_action_percent", float("inf")),
            ("complete_sources", False),
        ]:
            config = copy.deepcopy(self.config)
            config["pilot_verdict"]["teacher_forced"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                fit_recipe(config, self.rows)
        for field, value in [("score", 84.999), ("complete", False)]:
            config = copy.deepcopy(self.config)
            config["pilot_verdict"]["panels"]["train100"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                fit_recipe(config, self.rows)

    def test_g1_cannot_reduce_coverage_or_admit_heldout_ancestry(self):
        for rows in [self.rows[:1], self.rows + self.rows[:1]]:
            with self.assertRaises(ValueError):
                fit_recipe(self.config, rows)
        rows = copy.deepcopy(self.rows)
        rows[0]["parent_id"] = "heldout-a"
        with self.assertRaises(ValueError):
            fit_recipe(self.config, rows)

    def test_g1_budget_and_g0_recipe_are_preserved(self):
        for field, value in [
            ("epochs", 1),
            ("epochs", True),
            ("projected_train_seconds", 39600.01),
            ("projected_train_seconds", float("nan")),
            ("hard_wall_seconds", 43201),
        ]:
            config = dict(self.config, **{field: value})
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                fit_recipe(config, self.rows)
        for variant in ("G0-A", "G0-B"):
            self.assertEqual(
                fit_recipe({"variant": variant}, [{}] * 100),
                {"epochs": 15, "stop_loss": 0.05, "epoch_checkpoints": False},
            )
            with self.assertRaises(ValueError):
                fit_recipe({"variant": variant}, [{}] * 99)


if __name__ == "__main__":
    unittest.main()
