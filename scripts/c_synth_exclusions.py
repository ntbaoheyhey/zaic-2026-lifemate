"""Typed all-except goals solved from observed pantry and habit lists."""

from __future__ import annotations

import copy
import random
from datetime import timedelta

from v19_synthetic import call

TARGETS = {
    "pantry": ("items", "pantry.list_items", "pantry.consume", "item_id"),
    "habit_tracker": (
        "habits",
        "habit_tracker.list_habits",
        "habit_tracker.log",
        "habit_id",
    ),
}


def select_observed(app, observed, excluded, quantity, day):
    """Select every eligible record, independently of result order or phrasing."""
    collection = TARGETS[app][0]
    return [
        item
        for item in observed[collection]
        if item["name"] != excluded
        and (
            item["stock"] >= quantity
            if app == "pantry"
            else item.get("last_logged") != day
        )
    ]


def make_row(catalog, banks, app, sid, seed, templates):
    from c_synth_scenarios import FOODS, HABITS, QUALITIES, fixture, num
    from synthlib import make_env

    state, context, values = fixture(templates, app, sid, random.Random(seed))
    rng = random.Random(seed ^ 0xC16)
    collection, lookup_tool, target, id_argument = TARGETS[app]
    q, day = values["q"], values["day"].isoformat()
    names = (
        [name + " " + rng.choice(QUALITIES) for name in rng.sample(FOODS, 4)]
        if app == "pantry"
        else rng.sample(HABITS, 4)
    )
    prototype = state[app][collection][0]
    records = []
    for index, name in enumerate(names):
        item = copy.deepcopy(prototype)
        item.update(id=f"{sid}-listed-{index}", name=name)
        if app == "pantry":
            item.update(
                stock=q + rng.randint(0, 9),
                unit=banks[app]["list_exclusions"]["unit"],
            )
        else:
            item.update(
                last_logged=(values["day"] - timedelta(days=1)).isoformat(),
                streak=rng.randint(1, 8),
            )
        records.append(item)
    excluded_index = rng.randrange(len(records))
    excluded = records[excluded_index]["name"]
    others = [i for i in range(len(records)) if i != excluded_index]
    unavailable = (
        others if rng.random() < 0.25 else rng.sample(others, rng.randrange(3))
    )
    for index in unavailable:
        if app == "pantry":
            records[index]["stock"] = q - 1
        else:
            records[index]["last_logged"] = day
    rng.shuffle(records)
    state[app][collection] = records
    if app == "habit_tracker":
        state[app]["logs"] = []

    # Wording randomness cannot affect the typed fixtures or selected actions.
    words = random.Random(seed ^ 0xC1600)
    bank = banks[app]["list_exclusions"]
    spoken_day = (
        bank["days"]["today"]
        if values["day"] == values["today"]
        else bank["days"]["yesterday"]
    )
    if bank.get("date_styles") and words.random() < 0.75:
        spoken_day = words.choice(bank["date_styles"]).format(
            day=values["day"].day,
            month=values["day"].month,
            year=values["day"].year,
        )
    fields = {
        "q": num(q, words),
        "unit": bank["unit"],
        "day": spoken_day,
        "excluded": excluded,
    }
    row = {
        "id": sid,
        "audio_text": words.choice(bank["phrases"]).format(**fields),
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
            "target_tool": target,
            "condition_kind": "all_eligible_except_named",
            "selection_excluded": excluded,
            "selection_quantity": q,
            "selection_day": day,
            "read_uses": [
                {
                    "call": 0,
                    "purpose": "report",
                    "explanation": "The requested list determines all eligible IDs after the named exclusion and the stock/date predicate.",
                }
            ],
            "locked_spoken_slots": [str(v) for v in fields.values()]
            + bank["logic_words"],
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

    lookup = call(lookup_tool)
    observed = execute(lookup)
    chosen = select_observed(app, observed, excluded, q, day)
    calls, results = [lookup], [observed]
    for item in chosen:
        arguments = {id_argument: item["id"]}
        if app == "pantry":
            arguments["quantity"] = q
        else:
            arguments["date"] = day
        action = call(target, **arguments)
        calls.append(action)
        results.append(execute(action))
    row["meta"]["condition_decision"] = bool(chosen)
    row["meta"]["selected_ids"] = [item["id"] for item in chosen]
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    return row
