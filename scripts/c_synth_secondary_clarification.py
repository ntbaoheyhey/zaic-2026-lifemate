"""Paired clarification of secondary-tool slots, using U2 typed goals."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call


def make_row(
    catalog,
    banks,
    app,
    sid,
    seed,
    templates,
    *,
    resolved,
    fixture_sid=None,
    wording_seed=None,
):
    from c_synth_scenarios import fixture, goal, spoken_fields
    from synthlib import SPECS, make_env

    config = banks[app]["secondary_clarification"]
    fixture_sid = fixture_sid or sid
    state, context, values = fixture(templates, app, fixture_sid, random.Random(seed))
    target = config["tool"]
    typed = goal(app, target, state, values)
    slot = random.Random(seed ^ 0xC300).choice(sorted(config["slots"]))
    if slot not in SPECS[target]["parameters"].get("required", []):
        raise ValueError("Only a required slot may trigger clarification")
    wording = random.Random(seed ^ 0xC301)
    fields = spoken_fields(values, typed, wording)
    slot_bank = config["slots"][slot]
    pending = wording.choice(slot_bank["requests"]).format(**fields)
    answer_rng = random.Random(
        (wording_seed if wording_seed is not None else seed) ^ 0xC302
    )
    answer = answer_rng.choice(slot_bank["answers"]).format(**fields)
    row = {
        "id": sid,
        "audio_text": answer if resolved else pending,
        "context": context,
        "environment": state,
        "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C",
            "app": app,
            "family": "history_correction" if resolved else "ask",
            "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "read_uses": [],
            "target_tool": target,
            "contrast_group": "secondary-" + fixture_sid,
            "secondary_clarification": {
                "slot": slot,
                "value": typed["args"][slot],
                "resolved": resolved,
                "fixture_id": fixture_sid,
            },
            "locked_spoken_slots": [
                str(fields[key]) for key in ("symbol", "price", "direction", "reason")
            ]
            + config["logic_words"],
        },
    }
    env = make_env(row)
    before = env.get_state_hash()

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

    if app == "ecommerce":
        lookup = call("ecommerce.order_status")
        observed = execute(lookup)
        matches = [
            order
            for order in observed["orders"]
            if order["status"] == "delivered"
            and any(item["name"] == fields["item"] for item in order["items"])
        ]
        if len(matches) != 1:
            raise ValueError(
                "Return request must name a unique observed delivered order"
            )
        typed["args"]["order_id"] = matches[0]["id"]
        row["history"] = [
            {"role": "user", "audio_text": wording.choice(config["history_requests"])},
            {
                "role": "assistant",
                "text": config["history_reply"],
                "tool_calls": [lookup],
                "tool_results": [observed],
            },
        ]
        row["meta"]["locked_spoken_slots"].append(fields["item"])
    elif app != "stocks":
        raise ValueError("No authored secondary clarification for this app")
    ask = call("sys.ask_missing_info", tool_name=target, params=[slot])
    if resolved:
        response = execute(ask)
        if not response.get("waiting_for_user"):
            raise ValueError("Expected missing-slot response")
        row["history"] += [
            {"role": "user", "audio_text": pending},
            {
                "role": "assistant",
                "text": slot_bank["question"],
                "tool_calls": [ask],
                "tool_results": [response],
            },
        ]
    if env.get_state_hash() != before:
        raise ValueError("Lookup and clarification history must preserve state")
    action = call(target, **typed["args"]) if resolved else ask
    result = execute(action)
    if (env.get_state_hash() != before) != resolved:
        raise ValueError("Only a resolved required slot authorizes the action")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
