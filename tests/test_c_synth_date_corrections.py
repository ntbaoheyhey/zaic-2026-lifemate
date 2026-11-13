"""Independent checks that revised dates cannot reuse stale trip selections."""

import copy
import importlib
import unittest
from datetime import date, datetime
from pathlib import Path


class DateCorrectionTests(unittest.TestCase):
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
        cls.c = importlib.import_module("c_synth_date_corrections")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.templates = cls.s.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed=2500001, banks=None):
        return self.c.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000555",
            seed,
            self.templates,
        )

    def test_date_change_requires_new_trip_read_and_id(self):
        for seed in range(2500000, 2500020):
            row = self.row("train_bus_tickets", seed)
            old = row["history"][1]["tool_results"][0]["trips"][0]
            lookup, booking = row["label"]["tool_calls"]
            self.assertEqual(lookup["name"], "train_bus_tickets.search")
            self.assertNotEqual(lookup["arguments"]["date"], old["date"])
            self.assertNotEqual(booking["arguments"]["trip_id"], old["id"])
            env, before, results = self.runtime.replay(row)
            self.assertEqual(before["train_bus_tickets"]["bookings"], [])
            self.assertEqual(
                booking["arguments"]["trip_id"], results[0]["trips"][0]["id"]
            )
            after = env.get_state()["train_bus_tickets"]
            old_after = next(t for t in after["trips"] if t["id"] == old["id"])
            self.assertEqual(old_after["seats_left"], old["seats_left"])
            self.assertEqual(len(after["bookings"]), 1)

    def test_known_ids_are_reused_without_redundant_reads(self):
        for app in ("parking", "habit_tracker", "grocery"):
            for seed in range(2500000, 2500010):
                row = self.row(app, seed)
                calls = row["label"]["tool_calls"]
                self.assertEqual(len(calls), 1)
                args = calls[0]["arguments"]
                changed = row["meta"]["date_correction"]
                self.assertNotEqual(changed["previous"], changed["current"])
                key = {
                    "parking": "from_time",
                    "habit_tracker": "date",
                    "grocery": "delivery_time",
                }[app]
                actual = (
                    date.fromisoformat(args[key])
                    if key == "date"
                    else datetime.fromisoformat(args[key]).date()
                )
                self.assertEqual(actual.isoformat(), changed["current"])
                for turn in row["history"]:
                    for action in turn.get("tool_calls", []):
                        self.assertEqual(
                            self.runtime.SPECS[action["name"]]["kind"], "read"
                        )
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                self.assertTrue(
                    self.validator.worker((self.runtime.render(row), "trainer"))["pass"]
                )

    def test_wording_does_not_determine_calls_or_dates(self):
        changed = copy.deepcopy(self.banks)
        for app in self.c.TARGETS:
            changed[app]["date_corrections"]["answers"] = [
                "Ờ, " + p for p in changed[app]["date_corrections"]["answers"]
            ]
            first, second = self.row(app), self.row(app, banks=changed)
            self.assertNotEqual(first["audio_text"], second["audio_text"])
            self.assertEqual(first["label"], second["label"])
            self.assertEqual(first["environment"], second["environment"])
            self.assertEqual(first["state_hash_final"], second["state_hash_final"])

    def test_noise_cannot_reverse_date_correction(self):
        row = self.row("parking")
        original = row["audio_text"]
        patterns = {
            "patterns": [
                {"from": "thay", "to": "giữ", "weight": 1, "type": "substitution"},
                {"from": "không", "to": "", "weight": 1, "type": "deletion"},
            ]
        }
        self.assertFalse(self.generator.safe_noise(row, patterns, 2500001))
        self.assertEqual(row["audio_text"], original)
        self.assertNotIn("audio_text_asr", row)

    def test_calendar_prefix_is_not_duplicated_in_spoken_sentences(self):
        for app in self.c.TARGETS:
            for seed in range(2500000, 2500020):
                row = self.row(app, seed)
                for text in [row["audio_text"], *(
                    t["audio_text"] for t in row["history"] if t["role"] == "user"
                )]:
                    self.assertNotIn("ngày ngày", text)
                    self.assertTrue(text[0].isupper())


if __name__ == "__main__":
    unittest.main()
