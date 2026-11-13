"""Executed-history corrections preserve unrelated orders and restore old seats."""

import copy
import importlib
import unittest
from pathlib import Path


class ExecutedHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        banks = root / "work/c-synth/c17-banks"
        if not banks.exists():
            banks = root / "work/c-synth/banks"
        if not banks.exists():
            raise unittest.SkipTest("Optional C wording banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(banks)
        if not cls.banks["ecommerce"].get("executed_history"):
            raise unittest.SkipTest("Executed-history wording is not installed")
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_executed_history")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed=2700000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000717",
            seed,
            self.templates,
        )

    def test_cancel_uses_historical_created_order_and_preserves_earlier_orders(self):
        for seed in range(2700000, 2700020):
            row = self.row("ecommerce", seed)
            env, before, _ = self.runtime.replay(row)
            initial = row["environment"]["ecommerce"]
            after = env.get_state()["ecommerce"]
            created_id = row["history"][1]["tool_results"][-1]["order"]["id"]
            self.assertEqual(
                len(before["ecommerce"]["orders"]), len(initial["orders"]) + 1
            )
            self.assertEqual(
                row["label"]["tool_calls"],
                [
                    {
                        "name": "ecommerce.cancel_order",
                        "arguments": {"order_id": created_id},
                    }
                ],
            )
            self.assertEqual(after["cart"], [])
            for original in initial["orders"]:
                self.assertEqual(
                    next(o for o in after["orders"] if o["id"] == original["id"]),
                    original,
                )
            self.assertEqual(
                next(o for o in after["orders"] if o["id"] == created_id)["status"],
                "cancelled",
            )
            self.assertEqual(
                row["history"][1]["tool_results"][-1]["order"]["status"], "placed"
            )

    def test_rebook_restores_old_trip_and_consumes_only_new_trip_capacity(self):
        for seed in range(2700000, 2700030):
            row = self.row("train_bus_tickets", seed)
            env, before, _ = self.runtime.replay(row)
            after = env.get_state()["train_bus_tickets"]
            old_booking = before["train_bus_tickets"]["bookings"][0]
            cancel, search, book = row["label"]["tool_calls"]
            self.assertEqual(cancel["arguments"]["booking_id"], old_booking["id"])
            self.assertEqual(search["name"], "train_bus_tickets.search")
            self.assertEqual(search["arguments"]["date"], row["meta"]["revised_date"])
            self.assertNotEqual(book["arguments"]["trip_id"], old_booking["trip_id"])
            self.assertEqual(book["arguments"]["seats"], old_booking["seats"])
            for initial in row["environment"]["train_bus_tickets"]["trips"]:
                actual = next(t for t in after["trips"] if t["id"] == initial["id"])
                expected = initial["seats_left"]
                if initial["id"] == book["arguments"]["trip_id"]:
                    expected -= old_booking["seats"]
                self.assertEqual(actual["seats_left"], expected)
            self.assertEqual(
                [b["status"] for b in after["bookings"]], ["cancelled", "confirmed"]
            )
            self.assertEqual(
                row["history"][1]["tool_results"][-1]["booking"]["status"], "confirmed"
            )
            self.assertNotIn(
                "train_bus_tickets.my_bookings",
                [c["name"] for c in row["label"]["tool_calls"]],
            )

    def test_validator_accepts_both_formats_with_historical_writes(self):
        for app in ("ecommerce", "train_bus_tickets"):
            row = self.row(app)
            for value, form in (
                (row, "teammate"),
                (self.runtime.render(row), "trainer"),
            ):
                result = self.validator.worker((value, form))
                self.assertTrue(result["pass"], result)

    def test_wording_is_independent_and_cancellation_cannot_be_noised_away(self):
        banks = copy.deepcopy(self.banks)
        for app in ("ecommerce", "train_bus_tickets"):
            banks[app]["executed_history"]["answers"] = [
                "Ờ, " + p for p in banks[app]["executed_history"]["answers"]
            ]
            first, second = self.row(app), self.row(app, banks=banks)
            self.assertNotEqual(first["audio_text"], second["audio_text"])
            for key in ("environment", "label", "state_hash_final", "history"):
                self.assertEqual(first[key], second[key])
            patterns = {
                "patterns": [{"from": "hủy", "to": "", "weight": 1, "type": "deletion"}]
            }
            self.assertFalse(self.generator.safe_noise(first, patterns, 2700000))
            self.assertNotIn("audio_text_asr", first)


if __name__ == "__main__":
    unittest.main()
