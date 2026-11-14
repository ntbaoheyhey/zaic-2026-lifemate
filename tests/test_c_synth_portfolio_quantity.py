"""Observed quantities drive orders; missing holdings never produce zero orders."""

import copy
import importlib
import unittest
from pathlib import Path


class PortfolioQuantityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c47-banks"
        if not directory.exists():
            raise unittest.SkipTest("C portfolio wording banks absent")
        importlib.import_module("c_synth_intake")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(directory)
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_portfolio_quantity")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, case="fragmented", known=False, seed=5700000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "stocks", "syn-c-c99-004700",
            seed, self.templates, family="conditions", case=case, known=known,
        )

    def test_all_lots_are_summed_and_unrelated_symbol_is_untouched(self):
        for case in self.module.CASES:
            for seed in range(5700000, 5700020):
                unknown, known = self.row(case, False, seed), self.row(case, True, seed)
                self.assertEqual(unknown["environment"], known["environment"])
                self.assertEqual(unknown["state_hash_final"], known["state_hash_final"])
                for row in (unknown, known):
                    snapshot = copy.deepcopy(row)
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(row, snapshot)
                    symbol = row["meta"]["portfolio_quantity"]["symbol"]
                    qty = sum(h["quantity"] for h in before["stocks"]["holdings"] if h["symbol"] == symbol)
                    orders = [c for c in row["label"]["tool_calls"] if c["name"] == "stocks.place_order"]
                    self.assertEqual(len(orders), int(qty > 0))
                    if orders:
                        self.assertEqual(orders[0]["arguments"], {"symbol": symbol, "side": "sell", "quantity": qty})
                        self.assertEqual(env.get_state()["stocks"]["orders"][-1]["type"], "market")
                    for key in ("holdings", "quotes", "alerts"):
                        self.assertEqual(env.get_state()["stocks"].get(key), before["stocks"].get(key))
                    calls = row["label"]["tool_calls"]
                    self.assertEqual(sum(c["name"] == "stocks.get_portfolio" for c in calls), int(not row["meta"]["portfolio_quantity"]["known"]))
                    for form, data in (("teammate", row), ("trainer", self.runtime.render(row))):
                        result = self.validator.worker((data, form))
                        self.assertTrue(result["pass"], result)

    def test_wording_does_not_choose_quantities_and_semantic_noise_is_blocked(self):
        banks = copy.deepcopy(self.banks)
        config = banks["stocks"]["portfolio_quantity"]
        for mode in ("known", "unknown", "conditional_known", "conditional_unknown"):
            config[mode] = ["Ờ nhé, " + s for s in config[mode]]
        for known in (False, True):
            a, b = self.row(known=known), self.row(known=known, banks=banks)
            self.assertNotEqual(a["audio_text"], b["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(a[key], b[key])
        row = self.row()
        patterns = {"patterns": [{"from": "bán", "to": "mua", "weight": 1, "type": "substitution"}]}
        self.assertFalse(self.generator.safe_noise(row, patterns, 5700000))

    def test_observed_history_cannot_be_forged(self):
        row = self.row(known=True)
        row["history"][1]["tool_results"][0]["holdings"][0]["quantity"] += 10
        self.assertFalse(self.validator.worker((row, "teammate"))["pass"])

    def test_retained_quantity_boundaries_and_historical_contrasts(self):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c48-banks"
        if not directory.exists():
            self.skipTest("C retained-quantity wording banks absent")
        banks = self.scenarios.banks_at(directory)
        for case in self.module.CASES:
            for mode in self.module.RESERVE_MODES:
                for seed in range(5800000, 5800010):
                    pair = []
                    for known in (False, True):
                        row = self.module.make_row(
                            self.runtime.CATALOG, banks, "stocks", "syn-c-c99-004800",
                            seed, self.templates, family="conditions", case=case,
                            known=known, reserve_mode=mode,
                        )
                        pair.append(row)
                        env, before, _ = self.runtime.replay(row)
                        info = row["meta"]["portfolio_quantity"]
                        held = sum(h["quantity"] for h in before["stocks"]["holdings"]
                                   if h["symbol"] == info["symbol"])
                        reserve = info["retained_quantity"]
                        actions = [c for c in row["label"]["tool_calls"]
                                   if c["name"] == "stocks.place_order"]
                        if mode in ("at_floor", "below_floor") or case in ("absent", "zero"):
                            self.assertFalse(actions)
                            self.assertEqual(env.get_state(), before)
                        else:
                            self.assertEqual(len(actions), 1)
                            self.assertEqual(actions[0]["arguments"]["quantity"], held - reserve)
                            self.assertGreater(actions[0]["arguments"]["quantity"], 0)
                            self.assertEqual(actions[0]["arguments"]["side"], "sell")
                        self.assertEqual(env.get_state()["stocks"]["holdings"], before["stocks"]["holdings"])
                        self.assertEqual(sum(c["name"] == "stocks.get_portfolio"
                                             for c in row["label"]["tool_calls"]), int(not known))
                        for form, data in (("teammate", row), ("trainer", self.runtime.render(row))):
                            result = self.validator.worker((data, form))
                            self.assertTrue(result["pass"], result)
                    self.assertEqual(pair[0]["environment"], pair[1]["environment"])
                    self.assertEqual(pair[0]["state_hash_final"], pair[1]["state_hash_final"])

    def test_request_intent_words_survive_noise(self):
        for word in ("muốn", "cần"):
            for replacement in ("", "ngừng"):
                row = self.row()
                row["audio_text"] = f"Mình {word} bán cổ phiếu này."
                patterns = {"patterns": [{"from": word, "to": replacement,
                                          "weight": 1, "type": "substitution"}]}
                self.assertFalse(self.generator.safe_noise(row, patterns, 5800000))

    def test_retention_wording_does_not_select_action_and_floor_is_locked(self):
        directory = Path(__file__).resolve().parents[1] / "work/c-synth/c48-banks"
        if not directory.exists():
            self.skipTest("C retained-quantity wording banks absent")
        banks = self.scenarios.banks_at(directory)
        rewritten = copy.deepcopy(banks)
        for mode in ("conditional_unknown", "conditional_known"):
            rewritten["stocks"]["portfolio_reserve"][mode] = [
                "Ờ nha, " + s for s in rewritten["stocks"]["portfolio_reserve"][mode]
            ]
        rows = [self.module.make_row(
            self.runtime.CATALOG, b, "stocks", "syn-c-c99-004801", 5800003,
            self.templates, family="conditions", case="fragmented", known=False,
            reserve_mode="sell_excess",
        ) for b in (banks, rewritten)]
        self.assertNotEqual(rows[0]["audio_text"], rows[1]["audio_text"])
        for key in ("environment", "label", "state_hash_final"):
            self.assertEqual(rows[0][key], rows[1][key])
        row = copy.deepcopy(rows[0])
        spoken = row["meta"]["locked_spoken_slots"][-1]
        row["audio_text"] = spoken
        wrong_floor = str(row["meta"]["portfolio_quantity"]["retained_quantity"] + 10)
        self.assertFalse(self.generator.safe_noise(row, {"patterns": [
            {"from": spoken, "to": wrong_floor, "weight": 1, "type": "substitution"}
        ]}, 5800000))


if __name__ == "__main__":
    unittest.main()
