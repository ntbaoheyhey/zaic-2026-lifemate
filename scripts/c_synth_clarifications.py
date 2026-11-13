"""Turn a solved goal into a grounded missing-slot dialogue, without relabeling."""

from __future__ import annotations

import copy
import random
from datetime import date, datetime


def clarify(row, bank, seed):
    """Retain the solver label; supply its final missing slot in the current turn."""
    from c_synth_scenarios import num
    from synthlib import SPECS, make_env

    config = bank.get("clarification")
    actions = row["label"]["tool_calls"]
    if (
        not config
        or row["meta"]["family"] != "history_correction"
        or len(actions) != 1
        or actions[0]["name"] != config["tool"]
    ):
        return False
    action = actions[0]
    args = action["arguments"]
    slot = config["slot"]
    if slot not in SPECS[action["name"]]["parameters"]["required"]:
        raise ValueError("Clarification must resolve a required argument")
    rng = random.Random(seed ^ 0xC13)
    value = args[slot]
    words = {"unit": config.get("unit", "")}
    if slot == "date":
        day = date.fromisoformat(value)
        today = datetime.fromisoformat(row["context"]["current_time"]).date()
        delta = (day - today).days
        spoken = {-1: "hôm qua", 0: "hôm nay", 1: "ngày mai", 2: "ngày mốt"}
        words["value"] = spoken.get(delta, f"ngày {day.day}/{day.month}/{day.year}")
    elif slot == "to_lang":
        if value != "en":
            raise ValueError("This authored language bank only supports English")
        words["value"] = "tiếng Anh"
    else:
        words["value"] = num(value, rng)
    if "from_time" in args:
        start = datetime.fromisoformat(args["from_time"])
        words["when"] = (
            f"{start.hour} giờ ngày {start.day}/{start.month}/{start.year}"
        )
    words.update(
        side="mua" if args.get("side") == "buy" else "bán",
        symbol=args.get("symbol", ""),
        text=args.get("text", ""),
    )
    pending = rng.choice(config["requests"]).format(**words)
    answer = rng.choice(config["answers"]).format(**words)
    answer = answer[0].upper() + answer[1:]
    # Original history has a read/result pair, followed by an unexecuted proposal.
    # Replace that proposal with a genuine clarification exchange.
    prior = copy.deepcopy(row["history"][:2])
    if len(prior) != 2 or not prior[1].get("tool_results"):
        raise ValueError("Expected solver-grounded lookup history")
    ask = {
        "name": "sys.ask_missing_info",
        "arguments": {"tool_name": action["name"], "params": [slot]},
    }
    env = make_env(row)
    for turn in prior:
        for call in turn.get("tool_calls", []):
            env.call(call["name"], copy.deepcopy(call["arguments"]))
    before = env.get_state_hash()
    result = env.call(ask["name"], copy.deepcopy(ask["arguments"]))
    if not result.get("waiting_for_user") or env.get_state_hash() != before:
        raise ValueError("Historical clarification must leave state unchanged")
    row["history"] = prior + [
        {"role": "user", "audio_text": pending},
        {
            "role": "assistant",
            "text": config["question"],
            "tool_calls": [ask],
            "tool_results": [result],
        },
    ]
    row["audio_text"] = answer
    row.pop("audio_text_asr", None)
    row["meta"].pop("quantity_correction", None)
    row["meta"].pop("history_reference", None)
    row["meta"]["clarification"] = {
        "slot": slot,
        "value": value,
        "spoken_value": words["value"],
        "historical_ask": True,
    }
    row["meta"]["contrast"] = "resolved_missing_slot_act"
    row["meta"]["locked_spoken_slots"] += [str(value), words["value"], words["unit"]]
    return True
