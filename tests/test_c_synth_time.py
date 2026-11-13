"""Independent clock/day checks for spoken-time synthetic scenarios."""

import copy
import importlib
import random
import unittest
from datetime import date, datetime
from pathlib import Path


class SpokenTimeTests(unittest.TestCase):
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
        cls.t = importlib.import_module("c_synth_time")
        cls.templates = cls.s.blueprints(cls.runtime.CATALOG)

    def test_clock_numerals_and_day_periods(self):
        words = self.banks["parking"]["spoken_time"]["words"]
        for value, expected in (
            (15, "mười lăm"),
            (21, "hai mươi mốt"),
            (30, "ba mươi"),
            (45, "bốn mươi lăm"),
        ):
            self.assertEqual(self.t.spoken_number(value, words), expected)
        for hour, period in ((9, "sáng"), (12, "trưa"), (15, "chiều"), (19, "tối")):
            fields = self.t.clock_fields(hour, 45, words)
            self.assertEqual(fields["period"], period)
            self.assertEqual(fields["next_hour"] * 60 - 15, hour * 60 + 45)
            self.assertEqual(fields["h12"] + (12 if hour > 12 else 0), hour)

    def test_weekday_offsets_cross_month_year_and_week(self):
        bank = copy.deepcopy(self.banks["parking"])
        bank["spoken_time"]["calendar"] = []
        bank["spoken_time"]["relative"] = {}
        cases = [
            (date(2026, 2, 2), date(2026, 2, 1), "chủ nhật tuần trước"),
            (date(2026, 1, 31), date(2026, 2, 1), "chủ nhật tuần này"),
            (date(2026, 12, 31), date(2027, 1, 4), "thứ hai tuần tới"),
            (date(2024, 2, 28), date(2024, 2, 29), "thứ năm tuần này"),
        ]
        for today, day, expected in cases:
            v = self.t.configure(
                {"today": today, "day": day, "hour": 15}, bank, 2400000
            )
            self.assertEqual(v["spoken_day"], expected)
            self.assertEqual(v["day"], day)

    def test_solver_timestamps_and_replay_with_minutes(self):
        minute_values, styles, dates = set(), set(), set()
        for app in self.s.DATE_APPS:
            for seed in range(2400000, 2400040):
                row = self.s.make_row(
                    self.runtime.CATALOG,
                    self.banks,
                    app,
                    "date_time",
                    "syn-c-c99-000444",
                    seed,
                    self.templates,
                )
                _, _, values = self.s.fixture(
                    self.templates, app, row["id"], random.Random(seed)
                )
                planned = self.t.configure(values, self.banks[app], seed)
                meta = row["meta"]["temporal_variant"]
                self.assertEqual(meta, planned["temporal_variant"])
                minute_values.add(meta["minute"])
                styles.add(meta["clock"])
                dates.add(meta["date"])
                for call in row["label"]["tool_calls"]:
                    args = call["arguments"]
                    if "date" in args:
                        self.assertEqual(args["date"], values["day"].isoformat())
                    for key in ("from_time", "delivery_time"):
                        if key in args:
                            stamp = datetime.fromisoformat(args[key])
                            self.assertEqual(stamp.date(), values["day"])
                            self.assertEqual(stamp.hour, values["hour"])
                            self.assertEqual(stamp.minute, meta["minute"])
                            self.assertIn(planned["spoken_clock"], row["audio_text"])
                self.assertIn(
                    planned["spoken_day"].removeprefix("ngày "), row["audio_text"]
                )
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
        self.assertEqual(minute_values, {15, 30, 45})
        self.assertEqual(styles, {"exact", "half", "quarter_to"})
        self.assertEqual(dates, {"calendar", "relative", "weekday"})

    def test_phrase_rewrites_leave_typed_goal_unchanged(self):
        changed = copy.deepcopy(self.banks)
        for forms in changed["parking"]["spoken_time"]["clock"].values():
            forms[:] = ["Đúng " + phrase for phrase in forms]
        args = (
            self.runtime.CATALOG,
            self.banks,
            "parking",
            "date_time",
            "syn-c-c99-000445",
            2400059,
            self.templates,
        )
        row = self.s.make_row(*args)
        other = self.s.make_row(args[0], changed, *args[2:])
        self.assertNotEqual(row["audio_text"], other["audio_text"])
        self.assertEqual(row["label"], other["label"])
        self.assertEqual(row["state_hash_final"], other["state_hash_final"])


if __name__ == "__main__":
    unittest.main()
