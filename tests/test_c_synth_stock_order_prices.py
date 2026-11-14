"""Price presence must preserve market/limit intent and exact runtime state."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest.mock import patch


class StockOrderPriceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c33-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("C stock-price banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_stock_order_prices")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, limited, seed=4300000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "stocks",
            "syn-c-c99-000201" if limited else "syn-c-c99-000200",
            seed, self.templates, limited=limited,
            fixture_sid="syn-c-c99-000200", wording_seed=seed + int(limited),
        )

    def test_paired_orders_use_same_fixture_but_different_prices_and_types(self):
        sides = set()
        for seed in range(4300000, 4300060):
            market, limit = self.row(False, seed), self.row(True, seed)
            self.assertEqual(market["environment"], limit["environment"])
            self.assertEqual(market["context"], limit["context"])
            self.assertEqual(market["meta"]["contrast_group"], limit["meta"]["contrast_group"])
            args = limit["label"]["tool_calls"][0]["arguments"]
            sides.add(args["side"])
            for row, expected_mode in ((market, "market"), (limit, "limit")):
                calls = row["label"]["tool_calls"]
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0]["name"], "stocks.place_order")
                self.assertNotIn("type", calls[0]["arguments"])
                env, before, results = self.runtime.replay(row)
                order = results[0]["order"]
                self.assertEqual(order["type"], expected_mode)
                self.assertEqual(env.get_state()["stocks"]["orders"], before["stocks"]["orders"] + [order])
                for key in ("holdings", "quotes", "alerts"):
                    self.assertEqual(env.get_state()["stocks"].get(key), before["stocks"].get(key))
                self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])
            self.assertNotIn("price", market["label"]["tool_calls"][0]["arguments"])
            self.assertEqual(limit["label"]["tool_results"][0]["order"]["price"], args["price"])
            self.assertGreater(args["price"], 0)
            self.assertNotEqual(market["state_hash_final"], limit["state_hash_final"])
        self.assertEqual(sides, {"buy", "sell"})

    def test_wording_changes_cannot_choose_the_order_mode_or_price(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("market", "limit"):
            banks["stocks"]["stock_order_prices"][mode] = [
                "Ờm, " + text for text in banks["stocks"]["stock_order_prices"][mode]
            ]
        for limited in (False, True):
            original, paraphrase = self.row(limited), self.row(limited, banks=banks)
            self.assertNotEqual(original["audio_text"], paraphrase["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(original[key], paraphrase[key])

    def test_vietnamese_numbers_and_all_literal_slots_are_locked(self):
        for number, spoken in ((10, "mười"), (21, "hai mươi mốt"), (35, "ba mươi lăm"), (90, "chín mươi")):
            self.assertEqual(self.module.spoken_integer(number), spoken)
        styles = set()
        for seed in range(4300000, 4300060):
            row = self.row(True, seed)
            locks = row["meta"]["locked_spoken_slots"]
            for literal in locks[:4]:
                self.assertIn(literal, row["audio_text"])
            price = locks[2]
            styles.add("digits" if price.isdigit() else "thousands")
        self.assertEqual(styles, {"digits", "thousands"})

    def test_changed_required_price_schema_fails_instead_of_guessing(self):
        changed = copy.deepcopy(self.runtime.SPECS["stocks.place_order"])
        changed["parameters"]["required"].append("price")
        with (
            patch.dict(self.runtime.SPECS, {"stocks.place_order": changed}),
            self.assertRaisesRegex(ValueError, "must be optional"),
        ):
            self.row(False)
