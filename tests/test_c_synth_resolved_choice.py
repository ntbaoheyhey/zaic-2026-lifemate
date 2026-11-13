"""A resolved search ambiguity reuses history without guessing or re-reading."""

import copy
import importlib
import unittest
from pathlib import Path


class ResolvedChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        banks = root / "work/c-synth/c19-banks"
        if not banks.exists():
            raise unittest.SkipTest("Optional C resolved-choice banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(banks)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.choice = importlib.import_module("c_synth_disambiguation")
        cls.module = importlib.import_module("c_synth_resolved_choice")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed=2900000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000919",
            seed,
            self.templates,
        )

    def test_only_the_final_named_candidate_is_written_with_original_quantity(self):
        for app, (collection, target, key, _) in self.choice.TARGETS.items():
            for seed in range(2900000, 2900020):
                row = self.row(app, seed)
                history = row["history"][1]
                self.assertEqual(
                    history["tool_calls"][-1]["name"], "sys.ask_missing_info"
                )
                observed = history["tool_results"][0][collection]
                self.assertEqual(len(observed), 2)
                selected = next(
                    x for x in observed if x["name"] == row["meta"]["chosen_name"]
                )
                self.assertEqual(
                    row["label"]["tool_calls"],
                    [
                        {
                            "name": target,
                            "arguments": {
                                key: selected["id"],
                                "quantity": row["meta"]["requested_quantity"],
                            },
                        }
                    ],
                )
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                self.assertTrue(
                    self.validator.worker((self.runtime.render(row), "trainer"))["pass"]
                )

    def test_history_does_not_mutate_inventory_and_current_action_changes_one_choice(
        self,
    ):
        for app, (collection, _, key, _) in self.choice.TARGETS.items():
            row = self.row(app, 2900001)
            env, before, _ = self.runtime.replay(row)
            self.assertEqual(before[app], row["environment"][app])
            action = row["label"]["tool_calls"][0]
            target_id = action["arguments"][key]
            state = env.get_state()[app]
            if collection == "products":
                self.assertEqual(len(state["cart"]), 1)
                self.assertEqual(state["cart"][0]["product_id"], target_id)
            else:
                self.assertEqual(len(state["bookings"]), 1)
                self.assertEqual(state["bookings"][0]["event_id"], target_id)
                other = next(x for x in before[app][collection] if x["id"] != target_id)
                self.assertEqual(
                    other, next(x for x in state[collection] if x["id"] == other["id"])
                )
            self.assertTrue(row["meta"]["corrected_pending_choice"])
            self.assertIn(row["meta"]["chosen_name"], row["audio_text"])
            self.assertNotIn(
                row["meta"]["chosen_name"], row["history"][2]["audio_text"]
            )

    def test_wording_changes_do_not_change_typed_selection_or_effect(self):
        alternate = copy.deepcopy(self.banks)
        for app in self.choice.TARGETS:
            for field in ("answers", "pending", "corrections"):
                alternate[app]["resolved_choice"][field] = [
                    "Ờ, " + text for text in alternate[app]["resolved_choice"][field]
                ]
            for seed in (2900000, 2900001):
                original = self.row(app, seed)
                changed = self.row(app, seed, alternate)
                self.assertNotEqual(original["audio_text"], changed["audio_text"])
                for key in ("environment", "label", "state_hash_final"):
                    self.assertEqual(original[key], changed[key])


if __name__ == "__main__":
    unittest.main()
