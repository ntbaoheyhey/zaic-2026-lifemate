"""Pantry reserve boundaries change only the named item's observed excess."""

import copy
import importlib
import unittest
from pathlib import Path


class PantryReserveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c49-banks"
        if not directory.exists():
            raise unittest.SkipTest("C pantry reserve wording banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(directory)
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_pantry_reserve")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, case="excess", known=False, seed=5900000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "pantry", "syn-c-c99-004900",
            seed, self.templates, family="conditions", case=case, known=known,
        )

    def test_all_boundaries_and_history_use_exact_observed_excess(self):
        for case in self.module.CASES:
            for seed in range(5900000, 5900020):
                pair = [self.row(case, known, seed) for known in (False, True)]
                self.assertEqual(pair[0]["environment"], pair[1]["environment"])
                self.assertEqual(pair[0]["state_hash_final"], pair[1]["state_hash_final"])
                for row in pair:
                    env, before, _ = self.runtime.replay(row)
                    info = row["meta"]["pantry_reserve"]
                    actions = [c for c in row["label"]["tool_calls"] if c["name"] == "pantry.consume"]
                    self.assertEqual(len(actions), int(case == "excess"))
                    expected = copy.deepcopy(before)
                    if actions:
                        action = actions[0]["arguments"]
                        item = next(i for i in expected["pantry"]["items"] if i["id"] == action["item_id"])
                        self.assertEqual(item["name"], info["name"])
                        self.assertEqual(action["quantity"], item["stock"] - info["retained_quantity"])
                        item["stock"] = info["retained_quantity"]
                    self.assertEqual(env.get_state(), expected)
                    self.assertEqual(sum(c["name"] == "pantry.list_items" for c in row["label"]["tool_calls"]), int(not info["known"]))
                    for form, data in (("teammate", row), ("trainer", self.runtime.render(row))):
                        result = self.validator.worker((data, form))
                        self.assertTrue(result["pass"], result)

    def test_wording_cannot_select_quantity_or_change_fixture(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("known", "unknown"):
            banks["pantry"]["pantry_reserve"][mode] = ["Ờ nha, " + s for s in banks["pantry"]["pantry_reserve"][mode]]
        a, b = self.row(), self.row(banks=banks)
        self.assertNotEqual(a["audio_text"], b["audio_text"])
        for key in ("environment", "label", "state_hash_final"):
            self.assertEqual(a[key], b[key])

    def test_forged_history_and_wrong_consumption_fail(self):
        row = self.row(known=True)
        row["history"][1]["tool_results"][0]["items"][0]["stock"] += 1
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])
        row = self.row()
        row["label"]["tool_calls"][-1]["arguments"]["quantity"] += 1
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])

    def test_noise_cannot_reverse_quantity_direction(self):
        generator = importlib.import_module("c_generate_synth")
        row = self.row()
        row["audio_text"] = "Giảm lượng đồ trong tủ."
        patterns = {"patterns": [{"from": "Giảm", "to": "Tăng",
                                   "weight": 1, "type": "substitution"}]}
        self.assertFalse(generator.safe_noise(row, patterns, 5900000))


if __name__ == "__main__":
    unittest.main()
