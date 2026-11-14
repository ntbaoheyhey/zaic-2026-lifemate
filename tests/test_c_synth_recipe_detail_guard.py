"""Exercise recipe detail guards against actual runtime observations."""

import copy
import importlib
import unittest
from pathlib import Path


class RecipeDetailGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c50-banks"
        if not directory.exists():
            raise unittest.SkipTest("C recipe detail wording banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(directory)
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_recipe_detail_guard")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, case="eligible", known=False, seed=6000000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "recipes", "syn-c-c99-005000",
            seed, self.templates, family="conditions", case=case, known=known,
        )

    def test_details_decide_save_and_preserve_other_recipes(self):
        for case in self.module.CASES:
            for seed in range(6000000, 6000020):
                pair = [self.row(case, known, seed) for known in (False, True)]
                self.assertEqual(pair[0]["environment"], pair[1]["environment"])
                self.assertEqual(pair[0]["state_hash_final"], pair[1]["state_hash_final"])
                for row in pair:
                    info = row["meta"]["recipe_detail_guard"]
                    calls = row["label"]["tool_calls"]
                    observed = (row["history"][1] if info["known"] else row["label"])["tool_results"]
                    self.assertTrue(all("steps" not in r for r in observed[0]["recipes"]))
                    detail = observed[1]
                    forbidden = any(info["excluded_equipment"] in s for s in detail["recipe"]["steps"])
                    expected_save = not forbidden and not detail["saved"]
                    self.assertEqual(expected_save, case == "eligible")
                    self.assertEqual(sum(c["name"] == "recipes.save" for c in calls), int(expected_save))
                    self.assertEqual(sum(c["name"] == "recipes.get" for c in calls), int(not info["known"]))
                    env, before, _ = self.runtime.replay(row)
                    after = env.get_state()
                    self.assertEqual(after["recipes"]["recipes"], before["recipes"]["recipes"])
                    for saved in before["recipes"]["saved"]:
                        self.assertIn(saved, after["recipes"]["saved"])
                    self.assertEqual(len(after["recipes"]["saved"]) - len(before["recipes"]["saved"]), int(expected_save))
                    for form, data in (("teammate", row), ("trainer", self.runtime.render(row))):
                        result = self.validator.worker((data, form))
                        self.assertTrue(result["pass"], result)

    def test_wording_does_not_choose_the_label(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("known", "unknown"):
            banks["recipes"]["recipe_detail_guard"][mode] = [
                "À nha, " + s for s in banks["recipes"]["recipe_detail_guard"][mode]
            ]
        a, b = self.row(), self.row(banks=banks)
        self.assertNotEqual(a["audio_text"], b["audio_text"])
        for key in ("environment", "label", "state_hash_final"):
            self.assertEqual(a[key], b[key])

    def test_forged_saved_history_and_wrong_recipe_are_rejected(self):
        row = self.row(known=True)
        row["history"][1]["tool_results"][1]["saved"] = True
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])
        row = self.row()
        target = row["label"]["tool_calls"][-1]["arguments"]["recipe_id"]
        other = next(r["id"] for r in row["environment"]["recipes"]["recipes"] if r["id"] != target)
        row["label"]["tool_calls"][-1]["arguments"]["recipe_id"] = other
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])

    def test_noise_cannot_reverse_saved_status(self):
        generator = importlib.import_module("c_generate_synth")
        row = self.row()
        row["audio_text"] = "Chưa lưu thì lưu."
        patterns = {"patterns": [{"from": "Chưa", "to": "Đã", "weight": 1, "type": "substitution"}]}
        self.assertFalse(generator.safe_noise(row, patterns, 6000000))


if __name__ == "__main__":
    unittest.main()
