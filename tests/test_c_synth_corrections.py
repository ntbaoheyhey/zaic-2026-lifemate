"""Semantic regression checks for explicit spoken quantity corrections."""

import copy
import importlib
import unittest
from pathlib import Path


class QuantityCorrectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        if not (root / "work/c-synth/banks").exists():
            raise unittest.SkipTest("Optional local wording banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(root / "work/c-synth/banks")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed, banks=None):
        return self.scenarios.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "history_correction",
            "syn-c-c99-000222",
            seed,
            self.templates,
        )

    def test_current_quantity_replaces_unexecuted_proposal(self):
        seen = set()
        for app, bank in self.banks.items():
            if not bank.get("quantity_corrections"):
                continue
            for seed in range(2200000, 2200025):
                row = self.row(app, seed)
                correction = row["meta"].get("quantity_correction")
                if not correction:
                    continue
                seen.add(app)
                old, new = correction["previous"], correction["current"]
                self.assertEqual(old, new + 1)
                self.assertIn(str(old), row["history"][-2]["audio_text"])
                self.assertNotIn("tool_calls", row["history"][-1])
                self.assertIn(str(old) + " " + bank["quantity_unit"], row["audio_text"])
                actions = row["label"]["tool_calls"]
                self.assertEqual(len(actions), 1)
                self.assertEqual(actions[0]["arguments"][correction["field"]], new)
                self.assertTrue(
                    self.validator.worker((row, "teammate"))["pass"]
                )
                before = self.runtime.replay(row)[1][app]
                after = self.runtime.replay(row)[0].get_state()[app]
                self.assertNotEqual(before, after)
                locks = row["meta"]["locked_spoken_slots"]
                self.assertIn(str(old), locks)
                self.assertIn(str(new), locks)
                self.assertIn("không", locks)
        self.assertEqual(
            seen,
            {
                "grocery", "parking", "pantry", "train_bus_tickets",
                "ecommerce", "event_tickets", "stocks",
            },
        )

    def test_correction_wording_does_not_change_solver_calls(self):
        changed = copy.deepcopy(self.banks)
        changed["grocery"]["quantity_corrections"] = [
            "Rephrased: " + phrase
            for phrase in changed["grocery"]["quantity_corrections"]
        ]
        first = self.row("grocery", 2200123)
        second = self.row("grocery", 2200123, changed)
        self.assertNotEqual(first["audio_text"], second["audio_text"])
        self.assertEqual(first["label"], second["label"])
        self.assertEqual(first["state_hash_final"], second["state_hash_final"])


if __name__ == "__main__":
    unittest.main()
