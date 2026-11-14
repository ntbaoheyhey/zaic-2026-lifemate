"""Generate market/limit contrasts using the catalog's optional price field."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call


def spoken_integer(value):
    """Spell the positive two-digit values used for quantities and thousands."""
    words = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
    tens, ones = divmod(value, 10)
    if not 1 <= tens <= 9:
        raise ValueError("Expected a two-digit positive integer")
    first = "mười" if tens == 1 else words[tens] + " mươi"
    if not ones:
        return first
    last = "lăm" if ones == 5 else "mốt" if ones == 1 and tens > 1 else words[ones]
    return first + " " + last


def make_row(
    catalog, banks, app, sid, seed, templates, *, limited,
    fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture
    from synthlib import SPECS, make_env

    if app != "stocks":
        raise ValueError("Stock order price scenario requires stocks")
    spec = SPECS["stocks.place_order"]["parameters"]
    if "price" in spec.get("required", ()):
        raise ValueError("Market order price must be optional in the catalog")
    if spec["properties"]["price"]["type"] != "integer":
        raise ValueError("Expected catalog price integer")
    fixture_sid = fixture_sid or sid
    state, context, values = fixture(templates, app, fixture_sid, random.Random(seed))
    quote_price = state[app]["quotes"][0]["price"]
    # Fix solver arguments before any wording choice. Deliberately make the
    # supplied limit differ from the quote so a missing price changes the result.
    delta = (1 + seed % 7) * 1000
    limit_price = quote_price + delta if seed % 2 else quote_price - delta
    arguments = {
        "symbol": values["symbol"], "side": values["side"], "quantity": values["q"],
    }
    if limited:
        arguments["price"] = limit_price
    wording = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC330)
    quantity = str(values["q"]) if wording.randrange(2) else spoken_integer(values["q"])
    price = wording.choice((
        str(limit_price), str(limit_price // 1000) + " nghìn",
        spoken_integer(limit_price // 1000) + " nghìn",
    ))
    fields = {
        "symbol": values["symbol"], "q": quantity, "limit_price": price,
        "side": "mua" if values["side"] == "buy" else "bán",
    }
    config = banks[app]["stock_order_prices"]
    mode = "limit" if limited else "market"
    row = {
        "id": sid, "audio_text": wording.choice(config[mode]).format(**fields),
        "context": context, "environment": state, "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "read_uses": [],
            "target_tool": "stocks.place_order",
            "contrast_group": "stock-price-" + fixture_sid,
            "stock_order_prices": {
                "limited": limited, "fixture_id": fixture_sid,
                "quote_price": quote_price, "limit_price": limit_price,
            },
            "locked_spoken_slots": list(fields.values()) + config["logic_words"],
        },
    }
    env = make_env(row)
    before = env.get_state_hash()
    action = call("stocks.place_order", **arguments)
    checked = env.validate(action["name"], action["arguments"])
    if not checked["ok"]:
        raise ValueError(checked)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result.get("done") is False:
        raise ValueError(result)
    expected_price = limit_price if limited else quote_price
    if result["order"]["type"] != mode or result["order"]["price"] != expected_price:
        raise ValueError("Runtime order does not match the chosen price mode")
    if env.get_state_hash() == before:
        raise ValueError("Order must change state")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
