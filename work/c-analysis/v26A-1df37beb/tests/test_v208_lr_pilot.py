import copy
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v20_train_core import cosine_lr, fit_recipe
from v208_lr_pilot import AUTHORIZATION


class MatchedPrefixTests(unittest.TestCase):
    def setUp(self):
        parent = [f"source-{i}" for i in range(3267)]
        order = parent.copy()
        random.Random(2026).shuffle(order)
        self.rows = [{"id": sid, "parent_id": sid} for sid in order[:1600]]
        self.config = {
            "authorization": AUTHORIZATION,
            "initiative": "I13",
            "fit_arm": "I13-LR",
            "variant": "I13",
            "parallelism": "single",
            "supervision": "all",
            "compact_json": False,
            "lora_input_autocast": True,
            "epochs": 3,
            "rank": 64,
            "learning_rate": 5e-5,
            "hard_wall_seconds": 14400,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "parent_source_ids": parent,
            "source_ids": order[:1600],
            "excluded_ancestry": ["heldout"],
        }

    def test_prefix_preserves_parent_schedule_and_fixed_lr_ratio(self):
        selected = fit_recipe(self.config, self.rows)
        self.assertEqual(selected["ordered_source_ids"], self.config["source_ids"])
        self.assertEqual(selected["schedule_total_updates"], 9801)
        for update in (0, 294, 295, 1399, 1599):
            self.assertAlmostEqual(
                cosine_lr(update, selected["schedule_total_updates"], peak=5e-5),
                cosine_lr(update, 9801, peak=2e-4) / 4,
            )

    def test_reordered_or_contaminated_prefix_cannot_train(self):
        for rows in (self.rows[::-1], self.rows[:-1]):
            with self.assertRaises(ValueError):
                fit_recipe(self.config, rows)
        rows = copy.deepcopy(self.rows)
        rows[700]["parent_id"] = "heldout"
        with self.assertRaises(ValueError):
            fit_recipe(self.config, rows)

    def test_budget_initialization_and_recipe_changes_are_rejected(self):
        for key, value in (
            ("hard_wall_seconds", 14401),
            ("learning_rate", 2e-4),
            ("resume_directory", "previous-adapter"),
            ("parallelism", "ddp2"),
            ("supervision", "current"),
            ("compact_json", True),
            ("parent_source_ids", self.config["parent_source_ids"][::-1]),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                fit_recipe(dict(self.config, **{key: value}), self.rows)


if __name__ == "__main__":
    unittest.main()
