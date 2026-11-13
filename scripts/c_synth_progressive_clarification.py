"""Retain supplied arguments while asking only for still-missing required slots."""

from __future__ import annotations

import copy
import random
from datetime import datetime


def make_row(catalog, banks, app, sid, seed, templates, *, resolved):
    from c_synth_scenarios import make_row as grounded
    from c_synth_scenarios import num
    from synthlib import SPECS, make_env

    config = banks[app]["progressive_clarification"]
    row = grounded(
        catalog,
        banks,
        app,
        "history_correction",
        sid,
        seed,
        templates,
        paired=True,
    )
    actions = row["label"]["tool_calls"]
    if len(actions) != 1 or actions[0]["name"] != config["tool"]:
        raise ValueError("Expected one independently solved action")
    action = copy.deepcopy(actions[0])
    supplied, remaining = config["supplied_slot"], config["remaining_slot"]
    required = SPECS[action["name"]]["parameters"]["required"]
    if supplied == remaining or not {supplied, remaining}.issubset(required):
        raise ValueError("Progressive clarification needs two required slots")
    args = action["arguments"]
    rng = random.Random(seed ^ 0xC20)
    fields = {"quantity": num(args[supplied], rng)}
    if app == "parking":
        lot = next(
            item
            for item in row["history"][1]["tool_results"][0]["lots"]
            if item["id"] == args["lot_id"]
        )
        start = datetime.fromisoformat(args[remaining])
        minute = f" {start.minute} phút" if start.minute else ""
        fields.update(
            place=lot["area"],
            when=(
                f"{start.hour} giờ{minute} ngày {start.day}/{start.month}/{start.year}"
            ),
        )
    elif app == "stocks":
        fields.update(
            symbol=args["symbol"],
            side={"buy": "mua", "sell": "bán"}[args[remaining]],
        )
    else:
        raise ValueError("No authored progressive clarification for this app")

    def utterance(key):
        return rng.choice(config[key]).format(**fields)

    def ask(slots):
        return {
            "name": "sys.ask_missing_info",
            "arguments": {"tool_name": action["name"], "params": slots},
        }

    history = copy.deepcopy(row["history"][:2])
    env = make_env(row)
    initial_hash = env.get_state_hash()
    for turn in history:
        for call in turn.get("tool_calls", []):
            env.call(call["name"], copy.deepcopy(call["arguments"]))

    def clarification_turn(call, question):
        result = copy.deepcopy(env.call(call["name"], call["arguments"]))
        if not result.get("waiting_for_user") or env.get_state_hash() != initial_hash:
            raise ValueError("A clarification must not mutate app state")
        return {
            "role": "assistant",
            "text": question,
            "tool_calls": [call],
            "tool_results": [result],
        }

    history += [
        {"role": "user", "audio_text": utterance("requests")},
        clarification_turn(ask([supplied, remaining]), config["question_both"]),
    ]
    partial = utterance("partial")
    if resolved:
        history += [
            {"role": "user", "audio_text": partial},
            clarification_turn(ask([remaining]), config["question_remaining"]),
        ]
        text = utterance("answers")
        calls = [action]
    else:
        text = partial
        calls = [ask([remaining])]
    results = []
    for call in calls:
        if not env.validate(call["name"], call["arguments"])["ok"]:
            raise ValueError("Invalid typed progressive clarification action")
        result = copy.deepcopy(env.call(call["name"], call["arguments"]))
        if not result.get("ok") or result.get("done") is False:
            raise ValueError("Progressive clarification execution failed")
        results.append(result)
    if (env.get_state_hash() != initial_hash) != resolved:
        raise ValueError("Only a completely specified request may change state")
    row.update(
        audio_text=text,
        history=history,
        label={"tool_calls": calls, "tool_results": results},
        state_hash_final=env.get_state_hash(),
    )
    for key in ("quantity_correction", "history_reference", "contrast_group"):
        row["meta"].pop(key, None)
    row["meta"].update(
        family="history_correction" if resolved else "ask",
        contrast="progressively_resolved_act" if resolved else "still_missing_ask",
        progressive_clarification={
            "initially_missing": [supplied, remaining],
            "supplied_slot": supplied,
            "supplied_value": args[supplied],
            "remaining_slot": remaining,
            "remaining_value": args[remaining],
            "resolved": resolved,
        },
        read_uses=[],
        locked_spoken_slots=list(fields.values()) + config["logic_words"],
    )
    return row
