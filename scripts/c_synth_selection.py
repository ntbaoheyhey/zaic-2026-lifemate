"""Typed cheapest-eligible goals over actual U2 tool observations."""

from __future__ import annotations

import copy

from v19_synthetic import call

CHOICE_APPS = {
    "grocery": ("products", "name", "price", "in_stock", "product_id"),
    "ecommerce": ("products", "name", "price", "in_stock", "product_id"),
    "parking": ("lots", "name", "price_per_hour", "available_spots", "lot_id"),
    "train_bus_tickets": ("trips", "operator", "price", "seats_left", "trip_id"),
    "event_tickets": ("events", "name", "price", "available", "event_id"),
}


def select_observed(app, result, excluded, quantity):
    """Choose from runtime results, independent of wording or fixture order."""
    collection, name_key, price_key, capacity_key, _ = CHOICE_APPS[app]
    minimum = 1 if app == "parking" else quantity
    eligible = [
        record
        for record in result[collection]
        if record[name_key] != excluded
        and (
            record[capacity_key] is True
            if capacity_key == "in_stock"
            else record[capacity_key] >= minimum
        )
    ]
    return min(eligible, key=lambda r: r[price_key]) if eligible else None


def choice_row(state, context, values, bank, app, sid, seed, rng):
    from c_synth_scenarios import ACTION, goal, spoken_fields
    from synthlib import make_env

    collection, name_key, price_key, capacity_key, id_argument = CHOICE_APPS[app]
    base = copy.deepcopy(state[app][collection][0])
    tags = rng.sample(bank["selection_names"], 3)
    prices = rng.sample(range(8, 80), 3)
    query = rng.choice(bank["selection_queries"])
    records = []
    for index, (tag, price) in enumerate(zip(tags, prices, strict=True)):
        record = copy.deepcopy(base)
        if index:
            record["id"] += f"-option-{index}"
        record[name_key] = tag if app == "train_bus_tickets" else query + " " + tag
        if app == "parking":
            record[name_key] = bank["selection_prefix"] + values["place"] + " " + tag
        record[price_key] = price * 1000
        record[capacity_key] = (
            True if capacity_key == "in_stock" else values["q"] + index + 2
        )
        if app == "train_bus_tickets":
            record["depart"] = f"{9 + index * 2:02d}:00"
            record["arrive"] = f"{11 + index * 2:02d}:00"
        records.append(record)
    excluded_index = rng.randrange(3)
    excluded = records[excluded_index][name_key]
    other_indices = [i for i in range(3) if i != excluded_index]
    no_eligible = rng.random() < 0.25
    unavailable_indices = other_indices if no_eligible else [rng.choice(other_indices)]
    # Some rows retain both eligible options, making the price ranking decisive.
    if not no_eligible and rng.random() < 0.5:
        unavailable_indices = []
    for index in unavailable_indices:
        records[index][capacity_key] = False if capacity_key == "in_stock" else 0
    rng.shuffle(records)
    state[app][collection] = records
    target = app + "." + ACTION[app]
    typed_goal = goal(app, target, state, values)
    fields = spoken_fields(values, typed_goal, rng)
    fields.update(query=query, excluded=excluded)
    lookup = copy.deepcopy(typed_goal["reads"][0])
    if app in ("grocery", "ecommerce", "event_tickets"):
        lookup["arguments"] = {"query": query}
    row = {
        "id": sid,
        "audio_text": rng.choice(bank["selection_phrases"]).format(**fields),
        "context": context,
        "history": [],
        "environment": state,
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C",
            "app": app,
            "family": "conditions",
            "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "condition_kind": "cheapest_eligible_named_exclusion",
            "selection_excluded": excluded,
            "selection_quantity": values["q"],
            "target_tool": target,
            "read_uses": [
                {
                    "call": 0,
                    "purpose": "report",
                    "explanation": "Explicit search; select the lowest-priced available result after the named exclusion, otherwise stop.",
                }
            ],
            "locked_spoken_slots": [
                str(fields[key]) for key in ("q", "day", "when", "query", "excluded")
            ]
            + bank["selection_logic_words"],
        },
    }
    env = make_env(row)
    observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not observed.get("ok"):
        raise ValueError(observed)
    chosen = select_observed(app, observed, excluded, values["q"])
    calls, results = [lookup], [observed]
    if chosen:
        arguments = {**typed_goal["args"], id_argument: chosen["id"]}
        action = call(target, **arguments)
        checked = env.validate(target, arguments)
        result = copy.deepcopy(env.call(target, arguments))
        if not checked["ok"] or not result.get("ok") or result.get("done") is False:
            raise ValueError((checked, result))
        calls.append(action)
        results.append(result)
    row["meta"]["condition_decision"] = chosen is not None
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    return row
