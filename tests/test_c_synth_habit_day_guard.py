"""Check duplicate prevention and actual habit-state effects at date boundaries."""
import copy
import importlib
import unittest
from pathlib import Path


class HabitDayGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c51-banks"
        if not directory.exists():
            raise unittest.SkipTest("C habit date wording banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(directory)
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_habit_day_guard")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, case="consecutive", known=False, seed=6100000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "habit_tracker", "syn-c-c99-005100",
            seed, self.templates, family="conditions", case=case, known=known,
        )

    def test_runtime_effects_and_known_history(self):
        for case in self.module.CASES:
            for seed in range(6100000, 6100010):
                pair = [self.row(case, known, seed) for known in (False, True)]
                self.assertEqual(pair[0]["environment"], pair[1]["environment"])
                self.assertEqual(pair[0]["state_hash_final"], pair[1]["state_hash_final"])
                for row in pair:
                    info = row["meta"]["habit_day_guard"]
                    env, before, _ = self.runtime.replay(row)
                    after = env.get_state()
                    old = next(h for h in before["habit_tracker"]["habits"] if h["name"] == info["name"])
                    new = next(h for h in after["habit_tracker"]["habits"] if h["id"] == old["id"])
                    calls = row["label"]["tool_calls"]
                    self.assertEqual(sum(c["name"] == "habit_tracker.list_habits" for c in calls), int(not info["known"]))
                    self.assertEqual(sum(c["name"] == "habit_tracker.log" for c in calls), int(case != "already_logged"))
                    self.assertEqual(len(after["habit_tracker"]["logs"]) - len(before["habit_tracker"]["logs"]), int(case != "already_logged"))
                    if case == "already_logged":
                        self.assertEqual(before, after)
                    else:
                        self.assertEqual(new["last_logged"], info["day"])
                        self.assertEqual(new["streak"], old["streak"] + 1 if case == "consecutive" else 1)
                    for other in before["habit_tracker"]["habits"]:
                        if other["id"] != old["id"]:
                            self.assertIn(other, after["habit_tracker"]["habits"])
                    for form, data in (("teammate", row), ("trainer", self.runtime.render(row))):
                        result = self.validator.worker((data, form))
                        self.assertTrue(result["pass"], result)

    def test_forged_history_or_wrong_date_fails_replay(self):
        row = self.row(known=True)
        row["history"][1]["tool_results"][0]["habits"][0]["last_logged"] = "2025-01-01"
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])
        row = self.row()
        row["label"]["tool_calls"][-1]["arguments"]["date"] = "2025-01-01"
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])

    def test_wording_never_selects_actions(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("unknown", "known"):
            banks["habit_tracker"]["habit_day_guard"][mode] = ["À nhé, " + s for s in banks["habit_tracker"]["habit_day_guard"][mode]]
        a, b = self.row(), self.row(banks=banks)
        self.assertNotEqual(a["audio_text"], b["audio_text"])
        for key in ("environment", "label", "state_hash_final"):
            self.assertEqual(a[key], b[key])

    def test_noise_cannot_reverse_unlogged_condition(self):
        generator = importlib.import_module("c_generate_synth")
        row = self.row()
        row["audio_text"] = "Chưa ghi thì ghi."
        patterns = {"patterns": [{"from": "Chưa", "to": "Đã", "weight": 1, "type": "substitution"}]}
        self.assertFalse(generator.safe_noise(row, patterns, 6100000))


if __name__ == "__main__":
    unittest.main()
