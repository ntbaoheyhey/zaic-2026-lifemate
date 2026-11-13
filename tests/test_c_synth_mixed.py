"""Independent semantic checks for mixed old/new synthetic requests."""

import copy
import importlib
import unittest
from datetime import datetime, timedelta
from pathlib import Path


class MixedTasksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        if not (cls.root / "work/c-synth/banks").exists():
            raise unittest.SkipTest("Optional local wording banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(cls.root / "work/c-synth/banks")
        cls.intake = importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed, banks=None):
        return self.scenarios.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "mixed",
            "syn-c-c99-000111",
            seed,
            self.templates,
        )

    def test_mixed_slots_dates_and_mutations(self):
        seen = set()
        for seed in range(2110000, 2110165):
            app = self.scenarios.APPS[seed % 11]
            row = self.row(app, seed)
            tool = row["meta"].get("mixed_old_tool")
            if not tool:
                continue
            seen.add(tool)
            self.assertNotIn("ghi chú", row["audio_text"])
            outcome = self.validator.worker((row, "teammate"))
            self.assertTrue(outcome["pass"], outcome)
            action = row["label"]["tool_calls"][-1]
            self.assertEqual(action["name"], tool)
            args = action["arguments"]
            old_app = tool.split(".")[0]
            self.assertNotEqual(old_app, app)
            env, before, _ = self.runtime.replay(row)
            self.assertNotEqual(before[old_app], env.get_state()[old_app])
            self.assertIn(tool, row["context"]["installed_apps"][old_app]["tools"])
            quoted = args.get("title", args.get("content", args.get("name")))
            self.assertIn(quoted, row["audio_text"])
            timestamp = args.get("start", args.get("time", args.get("due")))
            if timestamp:
                start = datetime.fromisoformat(timestamp)
                today = datetime.fromisoformat(row["context"]["current_time"])
                self.assertIn((start.date() - today.date()).days, range(1, 7))
                self.assertEqual(start.utcoffset(), timedelta(hours=7))
                self.assertIn(str(start.hour) + " giờ", row["audio_text"])
            if tool == "calendar.create_event":
                self.assertEqual(
                    datetime.fromisoformat(args["end"]) - start, timedelta(hours=2)
                )
                self.assertIn(args["location"], row["audio_text"])
            if tool == "tasks.add":
                self.assertEqual(args["priority"], "high")
                self.assertRegex(row["audio_text"], "ưu tiên cao|mức cao")
            if tool == "reminders.create":
                self.assertEqual(args["repeat"], "once")
                self.assertRegex(
                    row["audio_text"],
                    "duy nhất|một lần|một lượt|không lặp|khỏi lặp|đừng lặp|chỉ báo lần này|không nhắc định kỳ",
                )
            if tool == "shopping_list.add":
                self.assertGreater(args["quantity"], 0)
                self.assertIn(str(args["quantity"]), row["audio_text"])
        self.assertEqual(
            seen,
            {
                "shopping_list.add",
                "reminders.create",
                "calendar.create_event",
                "tasks.add",
            },
        )

    def test_mixed_wording_cannot_change_calls(self):
        changed = copy.deepcopy(self.banks)
        for bank in changed.values():
            for tool, phrases in bank["mixed_actions"].items():
                bank["mixed_actions"][tool] = [
                    f"Rephrased {i}: " + p for i, p in enumerate(phrases)
                ]
        compared = 0
        for seed in range(2120000, 2120040):
            first = self.row("parking", seed)
            second = self.row("parking", seed, changed)
            if first["meta"].get("mixed_old_tool"):
                self.assertNotEqual(first["audio_text"], second["audio_text"])
                self.assertEqual(first["label"], second["label"])
                self.assertEqual(first["state_hash_final"], second["state_hash_final"])
                compared += 1
        self.assertGreater(compared, 20)


if __name__ == "__main__":
    unittest.main()
