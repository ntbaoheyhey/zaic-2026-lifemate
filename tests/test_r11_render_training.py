import unittest

import test_fewshot_training
from r11_render_training import balanced, render


class RenderAugmentedTrainingTests(unittest.TestCase):
    def test_augmented_id_cannot_retrieve_original_source_as_demo(self):
        trajectory, catalog, bank, tokenizer, _ = (
            test_fewshot_training.FewShotTrainingTests().prepare()
        )
        source = trajectory["id"]
        trajectory.update(source_id=source, id=source + "_r4_1")
        pairs = render(trajectory, catalog, tokenizer, bank)
        self.assertEqual(len(pairs), len(trajectory["steps"]) + 1)
        self.assertTrue(pairs[-1]["terminal"])
        self.assertNotIn("FUTURE_TARGET_SENTINEL", pairs[0]["prompt"])
        self.assertIn("FUTURE_TARGET_SENTINEL", pairs[0]["completion"])
        for p in pairs:
            self.assertNotIn(source, p["demonstration_sources"])
            self.assertEqual(p["source_id"], source)
            self.assertTrue(p["id"].startswith(source + "_r4_1:"))

    def test_oracle_fields_cannot_be_rendered(self):
        trajectory, catalog, bank, tokenizer, _ = (
            test_fewshot_training.FewShotTrainingTests().prepare()
        )
        trajectory["source_id"] = trajectory["id"]
        trajectory["item"]["tool_filter_names"] = ["label"]
        with self.assertRaises(ValueError):
            render(trajectory, catalog, tokenizer, bank)

    def test_balance_uses_trajectories_not_turns_and_is_order_independent(self):
        rows = [
            {"id": str(i), "steps": [] if i < 2 else [{"action": "x"}] * 8}
            for i in range(30)
        ]
        selected = balanced(rows, 0.2)
        self.assertEqual(selected, balanced(list(reversed(rows)), 0.2))
        self.assertLessEqual(
            abs(sum(not r["steps"] for r in selected) / len(selected) - 0.2),
            1 / len(selected),
        )
        self.assertEqual(len({r["id"] for r in selected}), len(selected))
        with self.assertRaises(ValueError):
            balanced(rows[2:], 0.2)


if __name__ == "__main__":
    unittest.main()
