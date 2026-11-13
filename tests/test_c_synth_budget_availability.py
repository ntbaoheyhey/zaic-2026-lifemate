"""An affordable request must still stop when its observed capacity is insufficient."""

import copy
import importlib
import unittest
from pathlib import Path


class BudgetAvailabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        path = root / "work/c-synth/c24-banks"
        if not path.exists():
            raise unittest.SkipTest("Optional C joint-condition banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_total_budget")
        cls.banks = cls.scenarios.banks_at(path)
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)
        cls.apps = (
            "grocery",
            "ecommerce",
            "parking",
            "train_bus_tickets",
            "event_tickets",
        )

    def make_row(self, app, seed, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000924",
            seed,
            self.templates,
            with_availability=True,
        )

    def test_all_truth_combinations_and_inclusive_boundaries(self):
        for app in self.apps:
            combinations = set()
            offsets = set()
            for seed in range(3400000, 3400024, 2):
                with self.subTest(app=app, seed=seed):
                    row = self.make_row(app, seed)
                    budget = row["meta"]["total_budget"]
                    availability = row["meta"]["availability"]
                    affordable = budget["total"] <= budget["budget"]
                    observed = availability["observed"]
                    enough = (
                        observed is True
                        if availability["field"] == "in_stock"
                        else observed >= availability["minimum"]
                    )
                    combinations.add((affordable, enough))
                    offsets.add(budget["budget"] - budget["total"])
                    allowed = affordable and enough
                    self.assertEqual(row["meta"]["condition_decision"], allowed)
                    self.assertEqual(
                        len(row["label"]["tool_calls"]), 2 if allowed else 1
                    )
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(env.get_state() != before, allowed)
                    result = self.validator.worker((row, "teammate"))
                    self.assertTrue(result["pass"], result)
            self.assertEqual(
                combinations,
                {(False, False), (False, True), (True, False), (True, True)},
            )
            self.assertEqual(offsets, {-1000, 0, 1000})

    def test_words_do_not_change_either_predicate_or_actions(self):
        banks = copy.deepcopy(self.banks)
        for app in self.apps:
            banks[app]["budget_availability"]["phrases"] = [
                "Nè, " + text for text in banks[app]["budget_availability"]["phrases"]
            ]
            original = self.make_row(app, 3400002)
            changed = self.make_row(app, 3400002, banks)
            self.assertNotEqual(original["audio_text"], changed["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(original[key], changed[key])


if __name__ == "__main__":
    unittest.main()
