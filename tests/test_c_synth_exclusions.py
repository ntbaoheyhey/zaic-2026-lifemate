"""Behavioral checks for selective multi-item writes and all-ineligible lists."""

import copy
import importlib
import unittest
from pathlib import Path


class ListExclusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        if not (root / "work/c-synth/banks").exists():
            raise unittest.SkipTest("Optional local wording banks absent")
        cls.s = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.s.banks_at(root / "work/c-synth/banks")
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.c = importlib.import_module("c_synth_exclusions")
        cls.templates = cls.s.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed=2600000, banks=None):
        return self.c.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000616",
            seed,
            self.templates,
        )

    def test_stock_boundary_and_named_exception_are_both_required(self):
        items = [
            {"id": "enough", "name": "first", "stock": 3},
            {"id": "short", "name": "second", "stock": 2},
            {"id": "exception", "name": "third", "stock": 99},
        ]
        for order in (items, items[::-1]):
            selected = self.c.select_observed(
                "pantry", {"items": order}, "third", 3, ""
            )
            self.assertEqual([r["id"] for r in selected], ["enough"])
        self.assertEqual(
            self.c.select_observed("pantry", {"items": items}, "third", 4, ""), []
        )

    def test_previously_logged_date_is_skipped_but_another_day_is_eligible(self):
        items = [
            {"id": "done", "name": "first", "last_logged": "2026-02-10"},
            {"id": "new", "name": "second", "last_logged": "2026-02-09"},
            {"id": "exception", "name": "third", "last_logged": "2026-02-08"},
        ]
        selected = self.c.select_observed(
            "habit_tracker", {"habits": items}, "third", 1, "2026-02-10"
        )
        self.assertEqual([r["id"] for r in selected], ["new"])

    def test_replay_changes_every_eligible_item_and_nothing_else(self):
        empty, multi = set(), set()
        for app in self.c.TARGETS:
            for seed in range(2600000, 2600030):
                row = self.row(app, seed)
                meta = row["meta"]
                env, before, _ = self.runtime.replay(row)
                after = env.get_state()
                calls = row["label"]["tool_calls"]
                self.assertEqual(calls[0]["name"], self.c.TARGETS[app][1])
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                self.assertTrue(
                    self.validator.worker((self.runtime.render(row), "trainer"))["pass"]
                )
                if len(calls) == 1:
                    empty.add(app)
                    self.assertEqual(before, after)
                if len(calls) > 2:
                    multi.add(app)
                collection = self.c.TARGETS[app][0]
                action_ids = {c["arguments"][self.c.TARGETS[app][3]] for c in calls[1:]}
                expected = set()
                for item in before[app][collection]:
                    actual = next(
                        r for r in after[app][collection] if r["id"] == item["id"]
                    )
                    eligible = (
                        item["stock"] >= meta["selection_quantity"]
                        if app == "pantry"
                        else item["last_logged"] != meta["selection_day"]
                    ) and item["name"] != meta["selection_excluded"]
                    if eligible:
                        expected.add(item["id"])
                        if app == "pantry":
                            self.assertEqual(
                                actual["stock"],
                                item["stock"] - meta["selection_quantity"],
                            )
                        else:
                            self.assertEqual(
                                actual["last_logged"], meta["selection_day"]
                            )
                    else:
                        self.assertEqual(item, actual)
                self.assertEqual(action_ids, expected)
                if app == "habit_tracker":
                    self.assertEqual(
                        {r["habit_id"] for r in after[app]["logs"]}, expected
                    )
        self.assertEqual(empty, set(self.c.TARGETS))
        self.assertEqual(multi, set(self.c.TARGETS))

    def test_wording_changes_cannot_change_the_solver_or_state(self):
        revised = copy.deepcopy(self.banks)
        for app in self.c.TARGETS:
            revised[app]["list_exclusions"]["phrases"] = [
                "À, " + p for p in revised[app]["list_exclusions"]["phrases"]
            ]
            first, second = self.row(app), self.row(app, banks=revised)
            self.assertNotEqual(first["audio_text"], second["audio_text"])
            self.assertEqual(first["environment"], second["environment"])
            self.assertEqual(first["label"], second["label"])
            self.assertEqual(first["state_hash_final"], second["state_hash_final"])

    def test_noise_cannot_remove_the_exception(self):
        patterns = {
            "patterns": [
                {"from": word, "to": "", "weight": 1, "type": "deletion"}
                for word in ("trừ", "ngoài", "riêng", "đủ", "chưa", "đã")
            ]
        }
        for app in self.c.TARGETS:
            row = self.row(app)
            self.assertFalse(self.generator.safe_noise(row, patterns, 2600000))
            self.assertNotIn("audio_text_asr", row)

    def test_absolute_spoken_dates_preserve_the_resolved_day_and_actions(self):
        revised = copy.deepcopy(self.banks)
        revised["habit_tracker"]["list_exclusions"]["date_styles"] = [
            "ngày {day}/{month}/{year}"
        ]
        explicit = 0
        for seed in range(3200500, 3200520):
            original = self.row("habit_tracker", seed)
            changed = self.row("habit_tracker", seed, banks=revised)
            day = changed["meta"]["selection_day"]
            year, month, number = map(int, day.split("-"))
            if f"{number}/{month}/{year}" in changed["audio_text"]:
                explicit += 1
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(original[key], changed[key])
            for action in changed["label"]["tool_calls"][1:]:
                self.assertEqual(action["arguments"]["date"], day)
            self.assertTrue(self.validator.worker((changed, "teammate"))["pass"])
        self.assertGreater(explicit, 0)


if __name__ == "__main__":
    unittest.main()
