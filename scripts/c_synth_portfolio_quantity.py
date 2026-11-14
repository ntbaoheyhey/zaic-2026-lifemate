"""Derive one requested sell quantity from visible portfolio observations."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

CASES = ("single", "fragmented", "absent", "zero")
RESERVE_MODES = ("sell_excess", "at_floor", "below_floor")


def make_row(catalog, banks, app, sid, seed, templates, *, family, case=None, known=None,
             reserve_mode=None):
    from c_synth_scenarios import fixture, num
    from synthlib import make_env

    if app != "stocks" or family not in ("lookup_act", "history_correction", "conditions"):
        raise ValueError("Portfolio quantities require stocks and a supported family")
    if reserve_mode is not None and reserve_mode not in RESERVE_MODES:
        raise ValueError("Unknown retained-quantity scenario")
    conditional = family == "conditions" or reserve_mode is not None
    case = case or (CASES[(seed // 2) % 4] if conditional else CASES[seed % 2])
    if case not in CASES or (not conditional and case in ("absent", "zero")):
        raise ValueError("Absent holdings require an explicit conditional request")
    use_history = family == "history_correction" if known is None else known
    state, context, values = fixture(templates, app, sid, random.Random(seed))
    stock = state[app]
    typed = random.Random(seed ^ 0xC470)
    original = copy.deepcopy(stock["holdings"][0])
    symbol = values["symbol"]
    other = "Y" + symbol[1:]
    lots = typed.sample(range(1, 31), 3)
    holdings = [{**original, "symbol": other, "name": "Công ty bên cạnh", "quantity": lots[2] * 10}]
    if case != "absent":
        holdings.append({**original, "quantity": 0 if case == "zero" else lots[0] * 10})
    if case == "fragmented":
        holdings.append({**original, "quantity": lots[1] * 10, "avg_price": original["price"] + 1000})
    typed.shuffle(holdings)
    stock["holdings"] = holdings
    stock["quotes"].append({**copy.deepcopy(stock["quotes"][0]), "symbol": other, "name": "Công ty bên cạnh"})
    row = {
        "id": sid, "audio_text": "", "context": context, "history": [],
        "environment": state, "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": family, "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "stocks.place_order",
            "portfolio_quantity": {"case": case, "known": use_history, "symbol": symbol},
            "read_uses": [],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    lookup = call("stocks.get_portfolio")
    observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not observed.get("ok") or env.get_state() != before:
        raise ValueError("Portfolio lookup must succeed without mutation")
    # The quantity is computed from the tool result, including repeated lots.
    # Neither the fixture's random quantities nor wording supply action args.
    quantity = sum(h["quantity"] for h in observed["holdings"] if h["symbol"] == symbol)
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
    calls, results = [], []
    if not use_history:
        calls.append(lookup)
        results.append(observed)
        row["meta"]["read_uses"] = [{
            "call": 0, "purpose": "report",
            "explanation": "The requested portfolio report supplies the sum of all lots of the named symbol and determines whether there is any holding to sell.",
        }]
    if sell_quantity > 0:
        action = call("stocks.place_order", symbol=symbol, side="sell", quantity=sell_quantity)
        check = env.validate(action["name"], action["arguments"])
        if not check["ok"]:
            raise ValueError(check)
        effect = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not effect.get("ok") or effect.get("done") is False:
            raise ValueError(effect)
        calls.append(action)
        results.append(effect)
    final = env.get_state()[app]
    if len(final.get("orders", [])) != len(before[app].get("orders", [])) + int(sell_quantity > 0):
        raise ValueError("Exactly one requested order, or no order for an absent holding")
    for key in ("holdings", "quotes", "alerts"):
        if final.get(key) != before[app].get(key):
            raise ValueError("Placing an order must not alter holdings or unrelated state")
    if (env.get_state() != before) != (sell_quantity > 0):
        raise ValueError("Only positive observed quantity permits a state change")
    words = random.Random(seed ^ 0xC471)
    config = banks[app]["portfolio_reserve" if reserve_mode is not None else "portfolio_quantity"]
    view = ("conditional_" if conditional else "") + ("known" if use_history else "unknown")
    spoken_retained = num(retained, words)
    row["audio_text"] = words.choice(config[view]).format(symbol=symbol, retained=spoken_retained)
    if use_history:
        row["history"] = [
            {"role": "user", "audio_text": words.choice(config["history"])},
            {"role": "assistant", "text": "Đây là danh mục cổ phiếu và số lượng hiện có.",
             "tool_calls": [lookup], "tool_results": [observed]},
        ]
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"]["portfolio_quantity"]["observed_quantity"] = quantity
    row["meta"]["portfolio_quantity"]["sell_quantity"] = sell_quantity
    row["meta"]["condition_decision"] = sell_quantity > 0
    row["meta"]["locked_spoken_slots"] = [symbol, *config["logic_words"]]
    if reserve_mode is not None:
        row["meta"]["locked_spoken_slots"].append(spoken_retained)
    return row
