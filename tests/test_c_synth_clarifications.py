"""Clarification histories must not replay writes or alter the solved current goal."""

import copy
import importlib
import unittest
from pathlib import Path


class ClarificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        if not (root / "work/c-synth/banks").exists():
            raise unittest.SkipTest("Optional local wording banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(root / "work/c-synth/banks")
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.clarify = staticmethod(importlib.import_module("c_synth_clarifications").clarify)
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed):
        return self.scenarios.make_row(
            self.runtime.CATALOG, self.banks, app, "history_correction",
            "syn-c-c99-000333", seed, self.templates, paired=True,
        )

    def test_resolved_slot_keeps_solver_label_and_final_effect(self):
        covered = set()
        for app, bank in self.banks.items():
            if not bank.get("clarification"):
                continue
            for seed in range(2300000, 2300010):
                row = self.row(app, seed)
                original = copy.deepcopy(row)
                self.assertTrue(self.clarify(row, bank, seed))
                covered.add(app)
                self.assertEqual(row["label"], original["label"])
                self.assertEqual(row["environment"], original["environment"])
                self.assertEqual(row["state_hash_final"], original["state_hash_final"])
                self.assertNotEqual(row["audio_text"], original["audio_text"])
                last = row["history"][-1]
                action = row["label"]["tool_calls"][0]
                slot = row["meta"]["clarification"]["slot"]
                self.assertEqual(last["tool_calls"], [{
                    "name": "sys.ask_missing_info",
                    "arguments": {"tool_name": action["name"], "params": [slot]},
                }])
                self.assertEqual(row["meta"]["clarification"]["value"], action["arguments"][slot])
                self.assertIn(
                    row["meta"]["clarification"]["spoken_value"].casefold(),
                    row["audio_text"].casefold(),
                )
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                env, _, _ = self.runtime.replay(row)
                self.assertEqual(env.get_state_hash(), original["state_hash_final"])
                self.assertNotIn("quantity_correction", row["meta"])
                self.assertTrue(all(c["name"] != "sys.ask_missing_info" for c in row["label"]["tool_calls"]))
                rendered = self.runtime.render(row)
                self.assertTrue(self.validator.worker((rendered, "trainer"))["pass"])
                current = rendered["messages"][rendered["first_current_message"] :]
                trained_calls = [
                    call["function"]
                    for message in current
                    for call in message.get("tool_calls", [])
                ]
                self.assertEqual(trained_calls, row["label"]["tool_calls"])
        self.assertEqual(len(covered), 10)

    def test_answer_rewording_cannot_change_calls(self):
        first = self.row("parking", 2300042)
        second = copy.deepcopy(first)
        bank = copy.deepcopy(self.banks["parking"])
        bank["clarification"]["answers"] = ["Mình chọn {value} giờ nha."] * 20
        self.clarify(first, self.banks["parking"], 2300042)
        self.clarify(second, bank, 2300042)
        self.assertEqual(first["label"], second["label"])
        self.assertEqual(first["state_hash_final"], second["state_hash_final"])
        self.assertNotEqual(first["audio_text"], second["audio_text"])

    def test_no_artificial_question_when_no_supported_missing_slot(self):
        row = self.row("recipes", 2300000)
        original = copy.deepcopy(row)
        self.assertFalse(self.clarify(row, self.banks["recipes"], 2300000))
        self.assertEqual(row, original)


if __name__ == "__main__":
    unittest.main()
