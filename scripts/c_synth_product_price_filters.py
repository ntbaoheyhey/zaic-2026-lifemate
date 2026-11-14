"""Inclusive product-price filters with independently solved U2 fixtures."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

CAPS = (20000, 25000, 30000, 35000, 40000, 45000, 50000, 60000, 70000, 80000,
        90000, 100000, 110000, 120000, 130000, 140000, 150000, 160000, 180000, 200000)


def make_row(
    catalog, banks, app, sid, seed, templates, *, price_filter,
    price_case, fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture
    from synthlib import SPECS, make_env

    if app != "ecommerce" or price_case not in (0, 1, 2):
        raise ValueError("Product search requires ecommerce and one of three price cases")
    spec = SPECS["ecommerce.search"]["parameters"]
    if set(spec.get("required", [])) != {"query"}:
        raise ValueError("Query must be required and max_price must remain optional")
    if spec["properties"]["max_price"]["type"] != "integer":
        raise ValueError("The price cap must remain an integer")
    fixture_sid = fixture_sid or sid
    rng = random.Random(seed ^ 0xC360)
    state, context, _ = fixture(templates, app, fixture_sid, random.Random(seed))
    query = state[app]["products"][0]["name"]
    ceiling = rng.choice(CAPS)
    offsets = ((1000, 2000, 3000), (-1000, 0, 1000), (-2000, -1000, 0))[price_case]
    products = [
        {"id": f"{fixture_sid}-product-{i}", "name": query + " " + variant,
         "price": ceiling + offset, "category": "đồ dùng", "seller": "Gian Nắng Mai",
         "in_stock": i != 1, "unit": "cái"}
        for i, (variant, offset) in enumerate(zip(
            ("bản gọn", "bản tiêu chuẩn", "bản rộng"), offsets, strict=True,
        ))
    ]
    products.append({"id": fixture_sid + "-other", "name": "giá để giày",
                     "price": 1000, "category": "nội thất", "in_stock": True})
    rng.shuffle(products)
    state[app]["products"] = products
    arguments = {"query": query}
    if price_filter:
        arguments["max_price"] = ceiling
    # The typed goal and expected records precede all wording choices.
    expected = [p for p in products if p["name"].startswith(query + " ")
                and (not price_filter or p["price"] <= ceiling)]
    action = call("ecommerce.search", **arguments)
    config = banks[app]["product_price_filters"]
    words = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC361)
    spoken_cap = config["spoken_amounts"][str(ceiling)] if words.randrange(2) else str(ceiling)
    text = words.choice(config["capped" if price_filter else "all"]).format(
        query=query, ceiling=spoken_cap,
    )
    row = {
        "id": sid, "audio_text": text, "context": context,
        "environment": state, "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "ecommerce.search",
            "contrast_group": "product-price-" + fixture_sid,
            "product_price_filters": {"price_filter": price_filter, "price_case": price_case,
                                      "fixture_id": fixture_sid, "ceiling": ceiling},
            "read_uses": [{"call": 0, "purpose": "report", "explanation":
                           "The user asks to view matching products with an optional inclusive unit-price cap."}],
            "locked_spoken_slots": [query, spoken_cap, *config["logic_words"]],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    validation = env.validate(action["name"], action["arguments"])
    if not validation["ok"]:
        raise ValueError(validation)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result["products"] != expected:
        raise ValueError("Observed products disagree with the typed inclusive price goal")
    if env.get_state() != before:
        raise ValueError("Product search must not mutate state")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
