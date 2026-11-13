"""Total-price boundaries must use quantity rather than a unit-price shortcut."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest import mock


class TotalBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        banks = root / "work/c-synth/c22-banks"
        if not banks.exists():
            raise unittest.SkipTest("Optional C total-budget banks absent")
        scenarios = importlib.import_module("c_synth_scenarios")
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_total_budget")
        cls.banks = scenarios.banks_at(banks)
        cls.templates = scenarios.blueprints(cls.runtime.CATALOG)

    def make_row(self, app, seed, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000922",
            seed,
            self.templates,
        )

    def test_equality_is_affordable_but_a_larger_total_is_not(self):
        for app in self.module.PRICE_ROWS:
            offsets = set()
            for seed in range(3200000, 3200012):
                with self.subTest(app=app, seed=seed):
                    row = self.make_row(app, seed)
                    budget = row["meta"]["total_budget"]
                    self.assertEqual(
                        budget["total"], budget["unit_price"] * budget["quantity"]
                    )
                    offsets.add(budget["budget"] - budget["total"])
                    affordable = budget["total"] <= budget["budget"]
                    self.assertEqual(
                        len(row["label"]["tool_calls"]), 2 if affordable else 1
                    )
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(env.get_state() != before, affordable)
                    result = self.validator.worker((row, "teammate"))
                    self.assertTrue(result["pass"], result)
                    if not affordable and budget["quantity"] > 1:
                        self.assertLess(budget["unit_price"], budget["budget"])
            self.assertEqual(offsets, {-1000, 0, 1000})

    def test_words_cannot_change_the_budget_decision_or_action(self):
        banks = copy.deepcopy(self.banks)
        for app in self.module.PRICE_ROWS:
            banks[app]["total_budget"]["phrases"] = [
                "Ờ, " + p for p in banks[app]["total_budget"]["phrases"]
            ]
            original = self.make_row(app, 3200002)
            changed = self.make_row(app, 3200002, banks)
            self.assertNotEqual(original["audio_text"], changed["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(original[key], changed[key])

    def test_search_superset_selects_the_exact_requested_name(self):
        scenarios = importlib.import_module("c_synth_scenarios")
        original_fixture = scenarios.fixture

        def prefix_fixture(*args):
            state, context, values = original_fixture(*args)
            exact, larger = state["ecommerce"]["products"]
            exact["name"] = "sổ tay xanh ngọc"
            larger["name"] = exact["name"] + " loại lớn"
            larger["price"] = exact["price"] + 100000
            # Return the distractor first without changing the typed target.
            state["ecommerce"]["products"] = [larger, exact]
            return state, context, values

        original_goal = scenarios.goal

        def exact_goal(app, tool, state, values, index=0):
            return original_goal(app, tool, state, values, index=1)

        with (
            mock.patch.object(scenarios, "fixture", side_effect=prefix_fixture),
            mock.patch.object(scenarios, "goal", side_effect=exact_goal),
        ):
            row = self.make_row("ecommerce", 3200002)
        observed = row["label"]["tool_results"][0]["products"]
        self.assertEqual(len(observed), 2)
        use = row["meta"]["read_uses"][0]
        selected = observed[use["path"][1]]
        self.assertEqual(selected["name"], "sổ tay xanh ngọc")
        self.assertEqual(row["meta"]["total_budget"]["unit_price"], selected["price"])
        self.assertEqual(
            row["label"]["tool_calls"][-1]["arguments"]["product_id"], selected["id"]
        )
        result = self.validator.worker((row, "teammate"))
        self.assertTrue(result["pass"], result)


if __name__ == "__main__":
    unittest.main()
