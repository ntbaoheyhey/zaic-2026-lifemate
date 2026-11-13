"""Observed search cardinality decides clarification versus a grounded write."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

TARGETS = {
    "grocery": ("products", "grocery.add_to_cart", "product_id", "hộp"),
    "ecommerce": ("products", "ecommerce.add_to_cart", "product_id", "cái"),
    "event_tickets": ("events", "event_tickets.book", "event_id", "vé"),
}


def solve(app, observed, quantity):
    collection, target, key, _ = TARGETS[app]
    choices = observed[collection]
    if len(choices) != 1:
        return call("sys.ask_missing_info", tool_name=target, params=[key])
    return call(target, **{key: choices[0]["id"], "quantity": quantity})


def make_row(
    catalog,
    banks,
    app,
    sid,
    seed,
    templates,
    *,
    specified=False,
    fixture_sid=None,
    wording_seed=None,
):
    from c_synth_date_corrections import natural_sentence
    from c_synth_scenarios import FOODS, fixture, num
    from synthlib import make_env

    fixture_sid = fixture_sid or sid
    state, context, values = fixture(templates, app, fixture_sid, random.Random(seed))
    typed = random.Random(seed ^ 0xC18)
    collection, target, _key, unit = TARGETS[app]
    existing = state[app][collection]
    if app == "grocery":
        base = typed.choice(FOODS)
        names = [base + " hộp nhỏ", base + " hộp lớn"]
    elif app == "ecommerce":
        base = existing[0]["name"].rsplit(" ", 2)[0]
        names = [base + " xanh ngọc", base + " vàng nhạt"]
    else:
        base = existing[0]["name"]
        names = [base + " suất sáng", base + " suất tối"]
    choices = []
    for i, name in enumerate(names):
        item = copy.deepcopy(existing[i % len(existing)])
        item.update(id=fixture_sid + f"-choice-{i}", name=name)
        if collection == "products":
            item.update(unit=unit, in_stock=True)
        choices.append(item)
    selected = typed.choice(choices)["name"]
    typed.shuffle(choices)
    state[app][collection] = choices
    state[app]["cart" if collection == "products" else "bookings"] = []
    query = selected if specified else base
    words = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC1800)
    bank = banks[app]["candidate_choice"]
    quantity_words = num(values["q"], words)
    text = natural_sentence(
        words.choice(bank["phrases"]).format(query=query, q=quantity_words, unit=unit)
    )
    row = {
        "id": sid,
        "audio_text": text,
        "context": context,
        "history": [],
        "environment": state,
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C",
            "app": app,
            "family": "lookup_act" if specified else "ask",
            "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "target_tool": target,
            "candidate_choice": True,
            "choice_specified": specified,
            "fixture_source_id": fixture_sid,
            "locked_spoken_slots": [query, quantity_words] + bank["logic_words"],
            "read_uses": [],
        },
    }
    env = make_env(row)

    def execute(action):
        checked = env.validate(action["name"], action["arguments"])
        if not checked["ok"]:
            raise ValueError(checked)
        result = copy.deepcopy(
            env.call(action["name"], copy.deepcopy(action["arguments"]))
        )
        if not result.get("ok") or result.get("done") is False:
            raise ValueError(result)
        return result

    search = call(app + ".search", query=query)
    observed = execute(search)
    action = solve(app, observed, values["q"])
    result = execute(action)
    if action["name"] == "sys.ask_missing_info":
        row["meta"]["read_uses"] = [
            {
                "call": 0,
                "purpose": "clarify",
                "path": [collection],
                "op": "length_eq",
                "value": 1,
                "decision": False,
                "explanation": "Multiple observed matches leave the requested entity ID unresolved.",
            }
        ]
    row["meta"]["observed_choices"] = len(observed[collection])
    row["label"].update(tool_calls=[search, action], tool_results=[observed, result])
    row["state_hash_final"] = env.get_state_hash()
    return row
