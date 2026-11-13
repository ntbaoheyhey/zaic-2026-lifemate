"""Partial answers never justify guessing or re-asking a supplied required slot."""

import copy
import importlib
import unittest
from pathlib import Path


class ProgressiveClarificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c20-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("Optional C progressive clarification banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_progressive_clarification")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, resolved, seed=3000000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000920",
            seed,
            self.templates,
            resolved=resolved,
        )

    def test_partial_answer_asks_only_the_other_slot_without_state_change(self):
        for app, supplied, remaining in (
            ("parking", "hours", "from_time"),
            ("stocks", "quantity", "side"),
        ):
            for seed in range(3000000, 3000020):
                row = self.row(app, False, seed)
                self.assertEqual(
                    row["history"][3]["tool_calls"][0]["arguments"]["params"],
                    [supplied, remaining],
                )
                self.assertEqual(
                    row["label"]["tool_calls"],
                    [
                        {
                            "name": "sys.ask_missing_info",
                            "arguments": {
                                "tool_name": self.banks[app][
                                    "progressive_clarification"
                                ]["tool"],
                                "params": [remaining],
                            },
                        }
                    ],
                )
                env, before, _ = self.runtime.replay(row)
                self.assertEqual(before, env.get_state())
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                self.assertTrue(
                    self.validator.worker((self.runtime.render(row), "trainer"))["pass"]
                )

    def test_final_answer_retains_quantity_and_history_identity(self):
        for app in ("parking", "stocks"):
            for seed in range(3000000, 3000020):
                partial = self.row(app, False, seed)
                row = self.row(app, True, seed)
                metadata = row["meta"]["progressive_clarification"]
                self.assertEqual(row["history"][:4], partial["history"])
                self.assertEqual(row["history"][4]["audio_text"], partial["audio_text"])
                self.assertEqual(
                    row["history"][5]["tool_calls"], partial["label"]["tool_calls"]
                )
                self.assertEqual(len(row["label"]["tool_calls"]), 1)
                action = row["label"]["tool_calls"][0]
                self.assertEqual(
                    action["arguments"][metadata["supplied_slot"]],
                    metadata["supplied_value"],
                )
                self.assertEqual(
                    action["arguments"][metadata["remaining_slot"]],
                    metadata["remaining_value"],
                )
                env, before, _ = self.runtime.replay(row)
                self.assertNotEqual(before, env.get_state())
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                self.assertTrue(
                    self.validator.worker((self.runtime.render(row), "trainer"))["pass"]
                )
                if app == "parking":
                    observed = row["history"][1]["tool_results"][0]["lots"]
                    self.assertIn(
                        action["arguments"]["lot_id"], [x["id"] for x in observed]
                    )

    def test_phrasing_does_not_change_actions_or_effects(self):
        banks = copy.deepcopy(self.banks)
        for app in ("parking", "stocks"):
            for key in ("requests", "partial", "answers"):
                banks[app]["progressive_clarification"][key] = [
                    "Ờ, " + phrase
                    for phrase in banks[app]["progressive_clarification"][key]
                ]
            for resolved in (False, True):
                original = self.row(app, resolved)
                rewritten = self.row(app, resolved, banks=banks)
                self.assertNotEqual(original["audio_text"], rewritten["audio_text"])
                for key in ("environment", "label", "state_hash_final"):
                    self.assertEqual(original[key], rewritten[key])


if __name__ == "__main__":
    unittest.main()
