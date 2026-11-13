"""Two named items share one inclusive budget and an all-or-neither decision."""

from __future__ import annotations

import copy
import random
import re

from v19_synthetic import call

APPS = {"grocery": "products", "ecommerce": "products", "event_tickets": "events"}


def make_row(catalog, banks, app, sid, seed, templates):
    from c_synth_scenarios import ACTION, fixture, goal, spoken_fields
    from synthlib import make_env

    state, context, typed = fixture(templates, app, sid, random.Random(seed))
    words = random.Random(seed ^ 0xC23)
    target = app + "." + ACTION[app]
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
            "condition_kind": "combined_total_budget",
        },
    }
    env = make_env(row)
    initial_hash = env.get_state_hash()
    reads, results, actions, phrases, items, locked = [], [], [], [], [], []
    observed_records = []
    for index in range(2):
        values = dict(typed)
        if index:
            values["q"] = 1 + (typed["q"] + seed) % 6
        objective = goal(app, target, state, values, index=index)
        requested_name = objective["fields"]["item"]
        matches = [x for x in observed_records if x[2]["name"] == requested_name]
        if not matches:
            lookup = objective["reads"]
            if len(lookup) != 1:
                raise ValueError("A named item needs one catalog lookup")
            lookup = copy.deepcopy(lookup[0])
            observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
            if observed.get("ok") is not True or env.get_state_hash() != initial_hash:
                raise ValueError("Price lookup failed or changed state")
            read_index = len(reads)
            reads.append(lookup)
            results.append(observed)
            observed_records.extend(
                (read_index, result_index, record)
                for result_index, record in enumerate(observed[APPS[app]])
            )
            matches = [x for x in observed_records if x[2]["name"] == requested_name]
        # A repeated result can describe the same record, but two distinct exact
        # names cannot be silently resolved from fixture identity.
        unique = {x[2]["id"]: x for x in matches}
        if len(unique) != 1:
            raise ValueError("Request must resolve one observed record per item")
        read_index, result_index, record = next(iter(unique.values()))
        quantity = objective["args"]["quantity"]
        price = record["price"]
        if type(price) is not int or type(quantity) is not int or quantity < 1:
            raise ValueError("Budget inputs must be integer prices and positive counts")
        args = dict(objective["args"])
        args["event_id" if app == "event_tickets" else "product_id"] = record["id"]
        actions.append(call(target, **args))
        fields = spoken_fields(values, objective, words)
        phrase = words.choice(banks[app]["tools"][target]).format(**fields).rstrip(". ")
        phrase = re.sub(r"^(?:Ờ|À), ", "", phrase)
        phrase = re.sub(r" (?:nha|giùm mình nhé|nghen|dùm tôi với)$", "", phrase)
        phrases.append(phrase)
        locked.extend(str(v) for v in fields.values() if isinstance(v, (str, int)))
        items.append(
            {
                "name": requested_name,
                "unit_price": price,
                "quantity": quantity,
                "cost": price * quantity,
                "read_call": read_index,
                "result_path": [APPS[app], result_index, "price"],
            }
        )
    total = sum(item["cost"] for item in items)
    budget = total + (-1000, 0, 1000)[seed % 3]
    allowed = total <= budget
    config = banks[app]["combined_budget"]
    row["audio_text"] = words.choice(config["phrases"]).format(
        first=phrases[0], second=phrases[1], budget=budget
    )
    uses = []
    for item in items:
        other_cost = total - item["cost"]
        threshold = (budget - other_cost) // item["quantity"] + 1
        exceeds = item["unit_price"] >= threshold
        if exceeds == allowed:
            raise ValueError("Observed-price predicate contradicts total cost")
        uses.append(
            {
                "call": item["read_call"],
                "purpose": "condition",
                "path": item["result_path"],
                "op": "gte",
                "value": threshold,
                "decision": exceeds,
                "action_when": False,
                "explanation": "After accounting for the other observed item cost, this integer unit price exceeds the shared budget. Perform both writes only when false.",
            }
        )
    calls = reads.copy()
    if allowed:
        for action in actions:
            validation = env.validate(action["name"], action["arguments"])
            if not validation["ok"]:
                raise ValueError(validation)
            result = copy.deepcopy(env.call(action["name"], action["arguments"]))
            if result.get("ok") is not True or result.get("done") is False:
                raise ValueError(result)
            calls.append(action)
            results.append(result)
    if (env.get_state_hash() != initial_hash) != allowed:
        raise ValueError("An over-budget request must make no writes")
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"].update(
        condition_decision=allowed,
        combined_budget={
            "items": items,
            "total": total,
            "budget": budget,
            "comparison": "lte",
        },
        target_tool=target,
        read_uses=uses,
        locked_spoken_slots=locked + [str(budget), *config["logic_words"]],
    )
    return row
