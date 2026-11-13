"""Inclusive total-cost conditions solved from observed unit prices and quantities."""

from __future__ import annotations

import copy
import random
import re

from v19_synthetic import call

PRICE_ROWS = {
    "grocery": ("products", "price", "product_id", "quantity"),
    "ecommerce": ("products", "price", "product_id", "quantity"),
    "parking": ("lots", "price_per_hour", "lot_id", "hours"),
    "train_bus_tickets": ("trips", "price", "trip_id", "seats"),
    "event_tickets": ("events", "price", "event_id", "quantity"),
    "stocks": (None, "price", None, "quantity"),
}


def make_row(catalog, banks, app, sid, seed, templates, *, with_availability=False):
    from c_synth_scenarios import ACTION, fixture, goal, spoken_fields
    from synthlib import make_env

    state, context, typed = fixture(templates, app, sid, random.Random(seed))
    if app == "stocks":
        typed["side"] = "buy"
    capacity_key = None
    minimum = None
    if with_availability:
        from c_synth_selection import CHOICE_APPS

        collection, _, _, capacity_key, _ = CHOICE_APPS[app]
        minimum = 1 if app == "parking" else typed["q"]
        enough = bool((seed // 2) % 2)
        state[app][collection][0][capacity_key] = (
            enough if capacity_key == "in_stock" else minimum if enough else minimum - 1
        )
    target = app + "." + ACTION[app]
    objective = goal(app, target, state, typed)
    words = random.Random(seed ^ 0xC22)
    fields = spoken_fields(typed, objective, words)
    reads = copy.deepcopy(objective["reads"])
    if app == "stocks":
        reads = [call("stocks.get_quote", symbol=typed["symbol"])]
    if len(reads) != 1:
        raise ValueError("A total-cost condition requires one price lookup")
    lookup_goal = goal(app, reads[0]["name"], state, typed)
    lookup_goal["args"] = reads[0]["arguments"]
    lookup_fields = spoken_fields(typed, lookup_goal, words)

    def phrase(tool, slots):
        text = words.choice(banks[app]["tools"][tool]).format(**slots).rstrip(". ")
        text = re.sub(r"^(?:Ờ|À), ", "", text)
        text = re.sub(r" (?:nha|giùm mình nhé|nghen|dùm tôi với)$", "", text)
        text = text.replace("ngày ngày ", "ngày ")
        return text

    request = phrase(target, fields)
    lookup = phrase(reads[0]["name"], lookup_fields)
    lookup = lookup[0].upper() + lookup[1:]
    row = {
        "id": sid,
        "audio_text": "",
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
            "condition_kind": "inclusive_total_budget",
        },
    }
    env = make_env(row)
    initial_hash = env.get_state_hash()
    observed = copy.deepcopy(env.call(reads[0]["name"], reads[0]["arguments"]))
    if not observed.get("ok") or env.get_state_hash() != initial_hash:
        raise ValueError("Price lookup failed or changed state")
    collection, price_field, id_slot, quantity_slot = PRICE_ROWS[app]
    if collection:
        options = observed[collection]
        requested_name = objective["fields"].get("item")
        matches = [
            (index, candidate)
            for index, candidate in enumerate(options)
            if requested_name is None or candidate.get("name") == requested_name
        ]
        if len(matches) != 1:
            raise ValueError("Budget request must identify exactly one observed item")
        record_index, record = matches[0]
        path = [collection, record_index, price_field]
    else:
        record = observed["quote"]
        path = ["quote", price_field]
    unit_price = record[price_field]
    action = call(target, **objective["args"])
    if id_slot:
        action["arguments"][id_slot] = record["id"]
    quantity = action["arguments"][quantity_slot]
    if type(unit_price) is not int or type(quantity) is not int or quantity < 1:
        raise ValueError("Budget fixtures require integer prices and positive counts")
    total = unit_price * quantity
    budget = total + (-1000, 0, 1000)[seed % 3]
    if budget <= 0:
        raise ValueError("A budget must be positive")
    affordable = total <= budget
    available = True
    if with_availability:
        available = (
            record[capacity_key] is True
            if capacity_key == "in_stock"
            else record[capacity_key] >= minimum
        )
    allowed = affordable and available
    # For integer prices, price >= floor(budget/quantity)+1 means over budget.
    over_budget_price = budget // quantity + 1
    exceeds = unit_price >= over_budget_price
    if affordable == exceeds:
        raise ValueError("Total-cost and observed-price predicates disagree")
    config = banks[app]["budget_availability" if with_availability else "total_budget"]
    row["audio_text"] = words.choice(config["phrases"]).format(
        lookup=lookup,
        action=request,
        quantity=fields["q"],
        unit=config["unit"],
        budget=budget,
        availability=config.get("availability", "").format(**fields),
    )
    calls, results = reads, [observed]
    if allowed:
        check = env.validate(action["name"], action["arguments"])
        if not check["ok"]:
            raise ValueError(check)
        result = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not result.get("ok") or result.get("done") is False:
            raise ValueError(result)
        calls.append(action)
        results.append(result)
    if (env.get_state_hash() != initial_hash) != allowed:
        raise ValueError("Only an affordable total may change state")
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"].update(
        condition_decision=allowed,
        total_budget={
            "unit_price": unit_price,
            "quantity": quantity,
            "total": total,
            "budget": budget,
            "comparison": "lte",
        },
        target_tool=target,
        read_uses=[
            {
                "call": 0,
                "purpose": "condition",
                "path": path,
                "op": "gte",
                "value": over_budget_price,
                "decision": exceeds,
                "action_when": False,
                "explanation": "For the requested integer quantity, this observed integer unit price exceeds the inclusive total budget. Act only when false.",
            }
        ],
        locked_spoken_slots=[
            str(value) for value in fields.values() if isinstance(value, (str, int))
        ]
        + [str(budget), config["unit"], *config["logic_words"]],
    )
    if with_availability:
        row["meta"]["condition_kind"] = "inclusive_budget_and_availability"
        row["meta"]["availability"] = {
            "field": capacity_key,
            "observed": record[capacity_key],
            "minimum": True if capacity_key == "in_stock" else minimum,
            "decision": available,
        }
        row["meta"]["budget_affordable"] = affordable
        row["meta"]["read_uses"].append(
            {
                "call": 0,
                "purpose": "condition",
                "path": [collection, record_index, capacity_key],
                "op": "eq" if capacity_key == "in_stock" else "gte",
                "value": True if capacity_key == "in_stock" else minimum,
                "decision": available,
                "explanation": "The named item must be available for the complete requested quantity, in addition to meeting the total budget.",
            }
        )
        row["meta"]["locked_spoken_slots"].append(
            config["availability"].format(**fields)
        )
    return row
