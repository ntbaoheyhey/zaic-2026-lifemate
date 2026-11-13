"""Typed changes to unexecuted dates, including fresh lookup after a trip changes."""

from __future__ import annotations

import copy
import random
import re
from datetime import timedelta

from v19_synthetic import call

TARGETS = {
    "grocery": "grocery.checkout",
    "parking": "parking.reserve",
    "train_bus_tickets": "train_bus_tickets.book",
    "habit_tracker": "habit_tracker.log",
}


def natural_sentence(text):
    """Avoid doubling the day prefix when calendar forms fill a day slot."""
    text = re.sub(r"\bngày ngày\b", "ngày", text)
    return text[0].upper() + text[1:]


def make_row(catalog, banks, app, sid, seed, templates):
    from c_synth_scenarios import fixture, goal, spoken_fields
    from c_synth_time import configure
    from synthlib import make_env

    state, context, values = fixture(templates, app, sid, random.Random(seed))
    rng = random.Random(seed ^ 0xC15)
    bank = banks[app]
    old = configure(values, bank, seed)
    previous = old["day"]
    revised = (
        (old["today"] if previous < old["today"] else previous - timedelta(days=1))
        if app == "habit_tracker"
        else previous + timedelta(days=rng.randint(1, 3))
    )
    new = configure({**values, "day": revised}, bank, seed)
    target = TARGETS[app]
    if app == "grocery":
        product = state[app]["products"][0]
        state[app]["cart"] = [
            {
                "product_id": product["id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": values["q"],
            }
        ]
    if app == "parking":
        state[app]["sessions"] = []
    if app == "train_bus_tickets":
        state[app]["bookings"] = []
    old_goal = goal(app, target, state, old)
    new_goal = goal(app, target, state, new)
    if app == "grocery":
        new_goal["args"]["delivery_time"] = (
            revised.isoformat() + f"T{new['hour']:02d}:{new['minute']:02d}:00+07:00"
        )
    if app == "train_bus_tickets":
        trip = copy.deepcopy(state[app]["trips"][0])
        trip.update(id=trip["id"] + "-revised-date", date=revised.isoformat())
        state[app]["trips"].append(trip)
        rng.shuffle(state[app]["trips"])

    def phrase(typed_goal):
        fields = spoken_fields(old, typed_goal, rng)
        fields["delivery"] = ", vào " + fields["when"]
        return natural_sentence(
            rng.choice(bank["tools"][typed_goal["tool"]]).format(**fields)
        )

    date_words = {"old_day": old["spoken_day"], "new_day": new["spoken_day"]}
    pending = rng.choice(bank["date_corrections"]["pending"]).format(
        request=phrase(old_goal).rstrip(". ")
    )
    answer = natural_sentence(
        rng.choice(bank["date_corrections"]["answers"]).format(**date_words)
    )
    row = {
        "id": sid,
        "audio_text": answer,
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
            "target_tool": target,
            "date_correction": {
                "previous": previous.isoformat(),
                "current": revised.isoformat(),
                "historical_write": False,
                "fresh_lookup_required": app == "train_bus_tickets",
            },
            "read_uses": [],
            "locked_spoken_slots": [
                *date_words.values(),
                *bank["date_corrections"]["logic_words"],
            ],
        },
    }
    env = make_env(row)

    def execute(action):
        check = env.validate(action["name"], action["arguments"])
        if not check["ok"]:
            raise ValueError(check)
        result = copy.deepcopy(
            env.call(action["name"], copy.deepcopy(action["arguments"]))
        )
        if not result.get("ok") or result.get("done") is False:
            raise ValueError(result)
        return result

    initial_hash = env.get_state_hash()
    if old_goal["reads"]:
        read = old_goal["reads"][0]
        lookup_goal = goal(app, read["name"], state, old)
        lookup_goal["args"] = read["arguments"]
        row["history"] += [
            {"role": "user", "audio_text": phrase(lookup_goal)},
            {
                "role": "assistant",
                "text": bank["date_corrections"]["lookup_reply"],
                "tool_calls": [read],
                "tool_results": [execute(read)],
            },
        ]
    row["history"] += [
        {"role": "user", "audio_text": pending},
        {"role": "assistant", "text": bank["date_corrections"]["wait_reply"]},
    ]
    if env.get_state_hash() != initial_hash:
        raise ValueError("An unexecuted proposal must not mutate history state")
    calls, results = [], []
    if app == "train_bus_tickets":
        lookup = copy.deepcopy(old_goal["reads"][0])
        lookup["arguments"]["date"] = revised.isoformat()
        observed = execute(lookup)
        candidates = [t for t in observed["trips"] if t["date"] == revised.isoformat()]
        if len(candidates) != 1:
            raise ValueError("Expected exactly one newly dated trip")
        new_goal["args"]["trip_id"] = candidates[0]["id"]
        calls.append(lookup)
        results.append(observed)
        row["meta"]["read_uses"] = [
            {
                "call": 0,
                "purpose": "report",
                "explanation": "The corrected date requires a fresh trip ID from search; the historical trip is for the old date.",
            }
        ]
    action = call(target, **new_goal["args"])
    calls.append(action)
    results.append(execute(action))
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    return row
