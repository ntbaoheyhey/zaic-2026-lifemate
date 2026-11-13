"""Two-item budget boundaries must prevent individually affordable partial writes."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest import mock


class CombinedBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        path = root / "work/c-synth/c23-banks"
        if not path.exists():
            raise unittest.SkipTest("Optional C combined-budget banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_combined_budget")
        cls.banks = cls.scenarios.banks_at(path)
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def make_row(self, app, seed, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000923",
            seed,
            self.templates,
        )

    def test_shared_budget_allows_two_writes_or_none(self):
        for app in self.module.APPS:
            offsets = set()
            for seed in range(3300000, 3300012):
                with self.subTest(app=app, seed=seed):
                    row = self.make_row(app, seed)
                    info = row["meta"]["combined_budget"]
                    self.assertEqual(
                        info["total"],
                        sum(i["unit_price"] * i["quantity"] for i in info["items"]),
                    )
                    offsets.add(info["budget"] - info["total"])
                    allowed = info["total"] <= info["budget"]
                    writes = [
                        c
                        for c in row["label"]["tool_calls"]
                        if c["name"] == row["meta"]["target_tool"]
                    ]
                    self.assertEqual(len(writes), 2 if allowed else 0)
                    if not allowed:
                        self.assertTrue(
                            all(i["cost"] < info["budget"] for i in info["items"])
                        )
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(env.get_state() != before, allowed)
                    checked = self.validator.worker((row, "teammate"))
                    self.assertTrue(checked["pass"], checked)
            self.assertEqual(offsets, {-1000, 0, 1000})

    def test_one_search_can_supply_both_named_records(self):
        original = self.scenarios.fixture

        def shared_result(*args):
            state, context, values = original(*args)
            first, second = state["ecommerce"]["products"]
            first["name"] = "sổ tay xanh ngọc"
            second["name"] = first["name"] + " loại lớn"
            return state, context, values

        with mock.patch.object(self.scenarios, "fixture", side_effect=shared_result):
            row = self.make_row("ecommerce", 3300001)
        calls = row["label"]["tool_calls"]
        self.assertEqual(
            [c["name"] for c in calls],
            ["ecommerce.search", "ecommerce.add_to_cart", "ecommerce.add_to_cart"],
        )
        self.assertEqual(
            {i["read_call"] for i in row["meta"]["combined_budget"]["items"]}, {0}
        )
        self.assertNotEqual(
            calls[1]["arguments"]["product_id"], calls[2]["arguments"]["product_id"]
        )
        checked = self.validator.worker((row, "teammate"))
        self.assertTrue(checked["pass"], checked)

    def test_wording_does_not_change_calls_or_state(self):
        banks = copy.deepcopy(self.banks)
        for app in self.module.APPS:
            banks[app]["combined_budget"]["phrases"] = [
                "Nè, " + p for p in banks[app]["combined_budget"]["phrases"]
            ]
            original = self.make_row(app, 3300001)
            changed = self.make_row(app, 3300001, banks)
            self.assertNotEqual(original["audio_text"], changed["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(original[key], changed[key])


if __name__ == "__main__":
    unittest.main()
