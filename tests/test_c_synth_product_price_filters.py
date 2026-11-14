"""Inclusive price filtering preserves boundary products and optional scope."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest.mock import patch


class ProductPriceFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c36-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("C product-price banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_product_price_filters")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, filtered, case, seed=4600000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "ecommerce",
            "syn-c-c99-000401" if filtered else "syn-c-c99-000400", seed,
            self.templates, price_filter=filtered, price_case=case,
            fixture_sid="syn-c-c99-000400", wording_seed=seed + int(filtered),
        )

    def test_six_cases_replay_and_price_boundary_is_inclusive(self):
        for seed in range(4600000, 4600020):
            for case, matching in enumerate((0, 2, 3)):
                all_prices, capped = self.row(False, case, seed), self.row(True, case, seed)
                self.assertEqual(all_prices["environment"], capped["environment"])
                self.assertEqual(all_prices["state_hash_final"], capped["state_hash_final"])
                self.assertEqual(all_prices["meta"]["contrast_group"], capped["meta"]["contrast_group"])
                for row, count in ((all_prices, 3), (capped, matching)):
                    self.assertEqual(len(row["label"]["tool_calls"]), 1)
                    result = row["label"]["tool_results"][0]["products"]
                    self.assertEqual(len(result), count)
                    self.assertFalse(any(p["id"].endswith("-other") for p in result))
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(env.get_state(), before)
                    self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])
                args = capped["label"]["tool_calls"][0]["arguments"]
                found = capped["label"]["tool_results"][0]["products"]
                self.assertTrue(all(p["price"] <= args["max_price"] for p in found))
                if case:
                    self.assertTrue(any(p["price"] == args["max_price"] for p in found))
                    # The user never requests an in-stock filter.
                    self.assertTrue(any(p["in_stock"] is False for p in found))

    def test_omitted_cap_is_not_filled_and_empty_search_is_still_called(self):
        all_prices, capped = self.row(False, 0), self.row(True, 0)
        self.assertEqual(set(all_prices["label"]["tool_calls"][0]["arguments"]), {"query"})
        self.assertEqual(set(capped["label"]["tool_calls"][0]["arguments"]), {"query", "max_price"})
        self.assertEqual(capped["label"]["tool_results"][0]["products"], [])

    def test_wording_does_not_choose_price_or_products(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("all", "capped"):
            banks["ecommerce"]["product_price_filters"][mode] = [
                "Nha bạn, " + text for text in banks["ecommerce"]["product_price_filters"][mode]
            ]
        for filtered in (False, True):
            row, changed = self.row(filtered, 1), self.row(filtered, 1, banks=banks)
            self.assertNotEqual(row["audio_text"], changed["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(row[key], changed[key])

    def test_changed_schema_requiring_cap_fails_closed(self):
        changed = copy.deepcopy(self.runtime.SPECS["ecommerce.search"])
        changed["parameters"]["required"].append("max_price")
        with (
            patch.dict(self.runtime.SPECS, {"ecommerce.search": changed}),
            self.assertRaisesRegex(ValueError, "remain optional"),
        ):
            self.row(False, 0)

    def test_invalid_case_fails(self):
        for case in (-1, 3):
            with self.assertRaisesRegex(ValueError, "three price cases"):
                self.row(True, case)
