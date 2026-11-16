            "cần",
            "muốn",
        portfolio_mode = (
            "portfolio_reserve" if getattr(args, "portfolio_reserve", False)
            else "portfolio_quantity" if getattr(args, "portfolio_quantity", False) else None
        )
        if portfolio_mode and not banks["stocks"].get(portfolio_mode):
                portfolio_mode
                from c_synth_portfolio_quantity import CASES, RESERVE_MODES, make_row
                    case=CASES[(count // 2) % 4] if family == "conditions" or portfolio_mode == "portfolio_reserve" else CASES[count % 2],
                    reserve_mode=RESERVE_MODES[count % 3] if portfolio_mode == "portfolio_reserve" else None,
    p.add_argument(
        "--portfolio-reserve", action="store_true",
        help="Sell only the observed quantity above an explicit requested retention floor",
    )
RESERVE_MODES = ("sell_excess", "at_floor", "below_floor")
def make_row(catalog, banks, app, sid, seed, templates, *, family, case=None, known=None,
             reserve_mode=None):
    from c_synth_scenarios import fixture, num
    if reserve_mode is not None and reserve_mode not in RESERVE_MODES:
        raise ValueError("Unknown retained-quantity scenario")
    conditional = family == "conditions" or reserve_mode is not None
    retained = 0
    if reserve_mode is not None:
        retained = {
            "sell_excess": (quantity // 20) * 10,
            "at_floor": quantity,
            "below_floor": quantity + typed.randint(1, 20) * 10,
        }[reserve_mode]
        # A nonnegative requested retention floor determines the excess.
        # No order is made when the observed quantity meets or falls below it.
        row["meta"]["portfolio_quantity"].update(
            reserve_mode=reserve_mode, retained_quantity=retained,
        )
    sell_quantity = max(0, quantity - retained)
    if sell_quantity > 0:
        action = call("stocks.place_order", symbol=symbol, side="sell", quantity=sell_quantity)
    if len(final.get("orders", [])) != len(before[app].get("orders", [])) + int(sell_quantity > 0):
    if (env.get_state() != before) != (sell_quantity > 0):
    config = banks[app]["portfolio_reserve" if reserve_mode is not None else "portfolio_quantity"]
    spoken_retained = num(retained, words)
    row["audio_text"] = words.choice(config[view]).format(symbol=symbol, retained=spoken_retained)
    row["meta"]["portfolio_quantity"]["sell_quantity"] = sell_quantity
    row["meta"]["condition_decision"] = sell_quantity > 0
    if reserve_mode is not None:
        row["meta"]["locked_spoken_slots"].append(spoken_retained)
        reserve = bank.get("portfolio_reserve")
        if reserve and (
            any(len(set(reserve.get(mode, []))) < 20 for mode in
                ("conditional_known", "conditional_unknown", "history"))
            or not reserve.get("logic_words")
        ):
            raise ValueError("Retained quantities require twenty authored forms per mode")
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

