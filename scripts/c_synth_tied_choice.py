"""Resolve explicit secondary ranking using observed candidate fields only."""

from __future__ import annotations

import copy
import random

from c_synth_selection import CHOICE_APPS
from v19_synthetic import call

APPS = ("parking", "train_bus_tickets", "event_tickets")
CASES = ("tie", "price_first", "unavailable_winner", "none_eligible")


def select_observed(app, observed, excluded, quantity):
    collection, name_key, price_key, capacity_key, _ = CHOICE_APPS[app]
    minimum = 1 if app == "parking" else quantity
    candidates = [
        r
        for r in observed[collection]
        if r[name_key] != excluded and r[capacity_key] >= minimum
    ]

    def rank(record):
        secondary = (
            record["depart"] if app == "train_bus_tickets" else -record[capacity_key]
        )
        return record[price_key], secondary

    candidates.sort(key=rank)
    if len(candidates) > 1 and rank(candidates[0]) == rank(candidates[1]):
        raise ValueError("The explicit ranking must identify a unique candidate")
    return candidates[0] if candidates else None


def make_row(catalog, banks, app, sid, seed, templates, *, case=None, known=None):
    from c_synth_scenarios import ACTION, fixture, goal, spoken_fields
    from synthlib import make_env

    if app not in APPS:
        raise ValueError("Unsupported secondary ranking app")
    case = case or CASES[(seed // 2) % len(CASES)]
    if case not in CASES:
        raise ValueError("Unknown secondary ranking case")
    use_history = bool(seed % 2) if known is None else known
    rng = random.Random(seed)
    state, context, values = fixture(templates, app, sid, rng)
    collection, name_key, price_key, capacity_key, id_slot = CHOICE_APPS[app]
    prototype = copy.deepcopy(state[app][collection][0])
    tags = rng.sample(banks[app]["selection_names"], 5)
    query = rng.choice(banks[app]["selection_queries"])
    price = rng.randrange(10, 80) * 1000
    q = values["q"]
    capacities = (q + 5, 0, q + 1, q + 4, q + 10)
    prices = (price - 2000, price - 1000, price, price, price + 1000)
    records = []
    for index in range(5):
        record = copy.deepcopy(prototype)
        record.update(id=f"{sid}-rank-{index}")
        record[name_key] = (
            tags[index] if app == "train_bus_tickets" else query + " " + tags[index]
        )
        if app == "parking":
            record[name_key] = "Bãi " + values["place"] + " " + tags[index]
        record[price_key] = prices[index]
        record[capacity_key] = capacities[index]
        if app == "train_bus_tickets":
            hour = (9, 11, 14, 12, 10)[index]
            record.update(depart=f"{hour:02d}:00", arrive=f"{hour + 2:02d}:00")
        records.append(record)
    excluded = records[0][name_key]
    if case == "price_first":
        records[2][price_key] -= 500
    elif case == "unavailable_winner":
        records[3][capacity_key] = 0
    elif case == "none_eligible":
        for record in records[2:]:
            record[capacity_key] = 0
    rng.shuffle(records)
    state[app][collection] = records
    # These are newly invented candidates. The inherited booking/session points
    # at the U2 entity replaced above and must not remain as a dangling reference.
    state[app]["sessions" if app == "parking" else "bookings"] = []
    target = app + "." + ACTION[app]
    typed_goal = goal(app, target, state, values)
    lookup = copy.deepcopy(typed_goal["reads"][0])
    if app == "event_tickets":
        lookup["arguments"] = {"query": query}
    words = random.Random(seed ^ 0xC27)
    fields = spoken_fields(values, typed_goal, words)
    fields.update(query=query, excluded=excluded)
    config = banks[app]["tied_choice"]
    row = {
        "id": sid,
        "audio_text": words.choice(
            config["known" if use_history else "unknown"]
        ).format(**fields),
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
            "condition_kind": "observed_secondary_ranking",
            "ranking_case": case,
            "known_ranking_in_history": use_history,
            "selection_excluded": excluded,
            "selection_quantity": q,
            "target_tool": target,
            "read_uses": [],
            "locked_spoken_slots": [
                str(fields[k]) for k in ("q", "day", "when", "query", "excluded")
            ]
            + config["logic_words"],
        },
    }
    env = make_env(row)
    before = env.get_state_hash()
    observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not observed.get("ok") or env.get_state_hash() != before:
        raise ValueError("Candidate lookup must succeed without mutation")
    chosen = select_observed(app, observed, excluded, q)
    calls, results = [], []
    if use_history:
        row["history"] = [
            {"role": "user", "audio_text": config["history_request"].format(**fields)},
            {
                "role": "assistant",
                "text": "Đây là danh sách mình vừa tra được.",
                "tool_calls": [lookup],
                "tool_results": [observed],
            },
        ]
    else:
        calls.append(lookup)
        results.append(observed)
        row["meta"]["read_uses"] = [
            {
                "call": 0,
                "purpose": "report",
                "explanation": "The explicitly requested lookup supplies price, capacity and the secondary ranking field; no option is booked when none qualifies.",
            }
        ]
    if chosen:
        arguments = {**typed_goal["args"], id_slot: chosen["id"]}
        action = call(target, **arguments)
        checked = env.validate(target, arguments)
        result = copy.deepcopy(env.call(target, arguments))
        if not checked["ok"] or not result.get("ok") or result.get("done") is False:
            raise ValueError((checked, result))
        calls.append(action)
        results.append(result)
    if (env.get_state_hash() != before) != (chosen is not None):
        raise ValueError(
            "The requested ranking must change exactly its selected option"
        )
    row["meta"]["condition_decision"] = chosen is not None
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    return row
