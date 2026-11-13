"""Ground status-dependent actions in runtime results or an explicit prior read."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

MODES = {
    "cancel_order": (
        "ecommerce",
        "orders",
        "order_status",
        "order_id",
        ("placed", "shipping"),
    ),
    "request_return": (
        "ecommerce",
        "orders",
        "order_status",
        "order_id",
        ("delivered",),
    ),
    "end_session": (
        "parking",
        "sessions",
        "list_sessions",
        "session_id",
        ("reserved",),
    ),
    "cancel": (
        "train_bus_tickets",
        "bookings",
        "my_bookings",
        "booking_id",
        ("confirmed",),
    ),
}
STATUSES = {
    "ecommerce": ("placed", "shipping", "delivered", "cancelled", "return_requested"),
    "parking": ("reserved", "ended"),
    "train_bus_tickets": ("confirmed", "cancelled"),
}


def make_row(
    catalog, banks, app, sid, seed, templates, *, mode=None, known=None, status=None
):
    from c_synth_scenarios import fixture
    from synthlib import make_env

    rng = random.Random(seed)
    state, context, values = fixture(templates, app, sid, rng)
    if mode is None:
        choices = [name for name, spec in MODES.items() if spec[0] == app]
        mode = choices[(seed // 2) % len(choices)]
    expected_app, collection, read_tool, id_slot, eligible = MODES[mode]
    if expected_app != app:
        raise ValueError("Status mode and app disagree")
    index = 1 if mode == "request_return" else 0
    record = state[app][collection][index]
    chosen_status = status or STATUSES[app][(seed // 3) % len(STATUSES[app])]
    if chosen_status not in STATUSES[app]:
        raise ValueError("Unsupported invented status")
    record["status"] = chosen_status
    if app == "ecommerce":
        state[app]["returns"] = []
        if chosen_status == "return_requested":
            state[app]["returns"].append(
                {
                    "id": sid + "-existing-return",
                    "order_id": record["id"],
                    "reason": "other",
                    "status": "requested",
                }
            )
        entity = record["items"][0]["name"]
    else:
        if len(state[app][collection]) != 1:
            raise ValueError("The authored request requires one existing record")
        entity = ""
    use_history = bool(seed % 2) if known is None else known
    config = banks[app]["status_guard"][mode]
    spoken_reason = {
        "wrong_item": "giao sai hàng",
        "damaged": "hàng bị vỡ",
        "changed_mind": "mình đổi ý",
        "other": "lý do khác",
    }[values["reason"]]
    fields = {"item": entity, "reason": spoken_reason}
    target = app + "." + mode
    lookup = call(app + "." + read_tool)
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
            "condition_kind": "observed_status_guard",
            "target_tool": target,
            "status_mode": mode,
            "known_status_in_history": use_history,
            "read_uses": [],
        },
    }
    env = make_env(row)
    before = env.get_state_hash()
    result = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not result.get("ok") or env.get_state_hash() != before:
        raise ValueError("Status lookup must succeed without a state change")
    candidates = result[collection]
    matches = [
        (i, candidate)
        for i, candidate in enumerate(candidates)
        if app != "ecommerce"
        or any(item.get("name") == entity for item in candidate["items"])
    ]
    if len(matches) != 1:
        raise ValueError("Requested status record is ambiguous")
    observed_index, observed = matches[0]
    decision = observed["status"] in eligible
    calls, results = [], []
    words = random.Random(seed ^ 0xC25)
    phrase_group = "known" if use_history else "unknown"
    row["audio_text"] = words.choice(config[phrase_group]).format(**fields)
    if use_history:
        row["history"] = [
            {"role": "user", "audio_text": config["history_request"].format(**fields)},
            {
                "role": "assistant",
                "text": "Đây là tình trạng mình vừa tra được.",
                "tool_calls": [lookup],
                "tool_results": [result],
            },
        ]
    else:
        calls.append(lookup)
        results.append(result)
        row["meta"]["read_uses"] = [
            {
                "call": 0,
                "purpose": "condition",
                "path": [collection, observed_index, "status"],
                "op": "eq",
                "value": status_value,
                "decision": observed["status"] == status_value,
                "explanation": "The observed status determines whether the requested action is permitted by the explicit condition.",
            }
            for status_value in eligible
        ]
    if decision:
        args = {id_slot: observed["id"]}
        if mode == "request_return":
            args["reason"] = values["reason"]
        action = call(target, **args)
        check = env.validate(target, args)
        effect = copy.deepcopy(env.call(target, args))
        if not check["ok"] or not effect.get("ok") or effect.get("done") is False:
            raise ValueError((check, effect))
        calls.append(action)
        results.append(effect)
    if (env.get_state_hash() != before) != decision:
        raise ValueError("Only an eligible observed status may cause a write")
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"].update(
        condition_decision=decision,
        observed_status=observed["status"],
        eligible_statuses=list(eligible),
        locked_spoken_slots=[entity, spoken_reason, *config["logic_words"]],
    )
    return row
