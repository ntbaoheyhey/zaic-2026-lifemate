"""Corrections to actions already executed in the visible conversation."""

from __future__ import annotations

import copy
import random
from datetime import timedelta

from v19_synthetic import call


def make_row(catalog, banks, app, sid, seed, templates):
    from c_synth_date_corrections import natural_sentence
    from c_synth_scenarios import fixture, goal, spoken_fields
    from c_synth_time import configure
    from synthlib import make_env

    if app not in ("ecommerce", "train_bus_tickets"):
        raise ValueError("Executed-history correction unsupported for this app")
    state, context, values = fixture(templates, app, sid, random.Random(seed))
    typed_rng = random.Random(seed ^ 0xC17)
    old = configure(values, banks[app], seed) if app == "train_bus_tickets" else values
    revised_day = old["day"] + timedelta(days=typed_rng.randint(1, 3))
    revised = (
        configure({**values, "day": revised_day}, banks[app], seed)
        if app == "train_bus_tickets"
        else values
    )
    if app == "train_bus_tickets":
        state[app]["bookings"] = []
        fresh = copy.deepcopy(state[app]["trips"][0])
        fresh.update(id=sid + "-new-date-trip", date=revised_day.isoformat())
        state[app]["trips"].append(fresh)
        typed_rng.shuffle(state[app]["trips"])
        old_target = "train_bus_tickets.book"
    else:
        product = state[app]["products"][0]
        state[app]["cart"] = [
            {
                "product_id": product["id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": old["q"],
            }
        ]
        old_target = "ecommerce.checkout"
    old_goal = goal(app, old_target, state, old)
    if app == "train_bus_tickets":
        old_goal["reads"][0]["arguments"]["date"] = old["day"].isoformat()
    words = random.Random(seed ^ 0xC1700)
    fields = spoken_fields(old, old_goal, words)
    bank = banks[app]["executed_history"]
    historical_request = natural_sentence(
        words.choice(banks[app]["tools"][old_target]).format(**fields)
    )
    correction_slots = (
        {"new_day": revised["spoken_day"]}
        if app == "train_bus_tickets"
        else {"address": old_goal["args"]["address"]}
    )
    current = natural_sentence(words.choice(bank["answers"]).format(**correction_slots))
    row = {
        "id": sid,
        "audio_text": current,
        "context": context,
        "history": [],
        "environment": state,
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C",
            "app": app,
            "family": "history_correction",
            "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "executed_history": True,
            "target_tool": "train_bus_tickets.book"
            if app == "train_bus_tickets"
            else "ecommerce.cancel_order",
            "read_uses": [],
            "locked_spoken_slots": list(correction_slots.values())
            + bank["logic_words"],
        },
    }
    env = make_env(row)

    def execute(action):
        validated = env.validate(action["name"], action["arguments"])
        if not validated["ok"]:
            raise ValueError(validated)
        result = copy.deepcopy(
            env.call(action["name"], copy.deepcopy(action["arguments"]))
        )
        if not result.get("ok") or result.get("done") is False:
            raise ValueError(result)
        return result

    historical_calls, historical_results = [], []
    if app == "train_bus_tickets":
        lookup = copy.deepcopy(old_goal["reads"][0])
        observation = execute(lookup)
        if len(observation["trips"]) != 1:
            raise ValueError("Historical request must identify exactly one trip")
        old_goal["args"]["trip_id"] = observation["trips"][0]["id"]
        historical_calls.append(lookup)
        historical_results.append(observation)
    action = call(old_target, **old_goal["args"])
    created = execute(action)
    historical_calls.append(action)
    historical_results.append(created)
    row["history"] = [
        {"role": "user", "audio_text": historical_request},
        {
            "role": "assistant",
            "text": bank["completed_reply"],
            "tool_calls": historical_calls,
            "tool_results": historical_results,
        },
    ]
    calls, results = [], []
    if app == "ecommerce":
        created_id = created["order"]["id"]
        cancellation = call("ecommerce.cancel_order", order_id=created_id)
    else:
        created_id = created["booking"]["id"]
        cancellation = call("train_bus_tickets.cancel", booking_id=created_id)
    calls.append(cancellation)
    results.append(execute(cancellation))
    if app == "train_bus_tickets":
        lookup = copy.deepcopy(old_goal["reads"][0])
        lookup["arguments"]["date"] = revised_day.isoformat()
        observed = execute(lookup)
        trips = observed["trips"]
        if len(trips) != 1 or trips[0]["date"] != revised_day.isoformat():
            raise ValueError("Corrected request must identify exactly one fresh trip")
        new_booking = call(
            "train_bus_tickets.book", trip_id=trips[0]["id"], seats=old["q"]
        )
        calls += [lookup, new_booking]
        results += [observed, execute(new_booking)]
        row["meta"]["read_uses"] = [
            {
                "call": 1,
                "purpose": "report",
                "explanation": "The revised date needs a fresh trip ID; the historical booking ID is reused only for cancellation.",
            }
        ]
        row["meta"]["revised_date"] = revised_day.isoformat()
    row["meta"]["historical_created_id"] = created_id
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    return row
