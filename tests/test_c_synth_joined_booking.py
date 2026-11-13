"""Independent state and read-set checks for route-specific cancellation."""

import copy
import importlib
import unittest
from pathlib import Path


class JoinedBookingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "work/c-synth/c26-banks"
        if not path.exists():
            raise unittest.SkipTest("Optional C joined-booking banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_joined_booking")
        cls.banks = cls.scenarios.banks_at(path)
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, case, known=False, banks=None, seed=3600000):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            "train_bus_tickets",
            "syn-c-c99-000926",
            seed,
            self.templates,
            case=case,
            known=known,
        )

    def test_join_filters_wrong_route_date_type_and_already_cancelled_records(self):
        for case, count in {
            "mixed": 1,
            "none_confirmed": 0,
            "no_matching_trip": 0,
            "no_matching_booking": 0,
            "multiple": 2,
        }.items():
            for seed in (3600000, 3600001, 3600002, 3600015):
                pair = []
                for known in (False, True):
                    with self.subTest(case=case, seed=seed, known=known):
                        row = self.row(case, known, seed=seed)
                        result = self.validator.worker((row, "teammate"))
                        self.assertTrue(result["pass"], result)
                        calls = row["label"]["tool_calls"]
                        self.assertEqual(len(calls), count + (0 if known else 2))
                        env, before, _ = self.runtime.replay(row)
                        after = env.get_state()["train_bus_tickets"]
                        before = before["train_bus_tickets"]
                        changed = {
                            a["id"]
                            for a, b in zip(after["bookings"], before["bookings"])
                            if a != b
                        }
                        targets = {
                            c["arguments"]["booking_id"]
                            for c in calls
                            if c["name"] == "train_bus_tickets.cancel"
                        }
                        self.assertEqual(changed, targets)
                        self.assertEqual(len(changed), count)
                        old_trips = {t["id"]: t for t in before["trips"]}
                        for trip in after["trips"]:
                            returned = sum(
                                b["seats"]
                                for b in before["bookings"]
                                if b["id"] in targets and b["trip_id"] == trip["id"]
                            )
                            self.assertEqual(
                                trip["seats_left"],
                                old_trips[trip["id"]]["seats_left"] + returned,
                            )
                        pair.append(row)
                self.assertEqual(pair[0]["state_hash_final"], pair[1]["state_hash_final"])

    def test_phrasings_never_select_booking_ids(self):
        banks = copy.deepcopy(self.banks)
        for view in ("known", "unknown"):
            banks["train_bus_tickets"]["joined_booking"][view] = [
                "Ờ, " + text
                for text in banks["train_bus_tickets"]["joined_booking"][view]
            ]
        before = self.row("multiple")
        after = self.row("multiple", banks=banks)
        self.assertNotEqual(before["audio_text"], after["audio_text"])
        for key in ("environment", "label", "state_hash_final"):
            self.assertEqual(before[key], after[key])


if __name__ == "__main__":
    unittest.main()
